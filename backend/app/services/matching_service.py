from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import JobPost, Location, User
from .ai_service import ai_service


class JobNotFoundError(Exception):
    pass


class ProfileNotCompleteError(Exception):
    pass


class MatchingService:
    def get_job_match(self, db: Session, user: User, job_id: int) -> dict[str, Any]:
        matches = self.get_job_matches(db, user, [job_id])
        if not matches:
            raise JobNotFoundError("Job not found")
        return matches[0]

    def get_job_matches(
        self, db: Session, user: User, job_ids: list[int]
    ) -> list[dict[str, Any]]:
        profile = user.profile
        if not profile:
            raise ProfileNotCompleteError("Please complete your profile first")

        rows = db.execute(
            select(JobPost, Location)
            .outerjoin(Location, Location.id == JobPost.location_id)
            .where(JobPost.id.in_(job_ids))
        ).all()
        return [self._score(profile, job, location) for job, location in rows]

    def _score(self, profile, job_post: JobPost, location: Location | None):
        location_text = self._build_location_text(location)
        scores = ai_service.calculate_job_match_score(
            profile,
            job_post,
            job_location_text=location_text,
        )

        overall_score = max(scores.get("overall_score", 0.0), 0.0)
        fit_score = max(scores.get("fit_score", overall_score), 0.0)

        return {
            "job_id": job_post.id,
            "title": job_post.title_raw,
            "fit_score": round(fit_score, 4),
            "match_percentage": round(overall_score * 100),
            "overall_score": round(overall_score, 4),
            "skill_match": round(scores.get("skill_match", 0.0), 4),
            "location_match": round(scores.get("location_match", 0.0), 4),
            "experience_match": round(scores.get("experience_match", 0.0), 4),
            "salary_match": round(scores.get("salary_match", 0.0), 4),
            "matching_skills": scores.get("matching_skills", []),
            "missing_skills": scores.get("missing_skills", []),
            "explanation": scores.get("explanation", ""),
        }

    @staticmethod
    def _build_location_text(location: Location | None) -> str:
        if not location:
            return ""

        parts = [
            location.raw,
            location.city,
            location.region,
            location.country,
        ]
        return " ".join(str(part) for part in parts if part)


matching_service = MatchingService()
