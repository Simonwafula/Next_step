# scrapers/postgres_db.py
import logging
import sys
from pathlib import Path
from typing import List, Tuple, Optional, Dict, Any
from datetime import datetime
from urllib.parse import urlparse

# Add the parent directory to the path to import from the main app
sys.path.append(str(Path(__file__).parent.parent))

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

try:
    from db.database import SessionLocal
    from db.models import JobPost
except ImportError:
    # Try absolute imports if relative imports fail
    from app.db.database import SessionLocal
    from app.db.models import JobPost

logging.basicConfig(level=logging.INFO)


class PostgresJobDatabase:
    def __init__(self):
        self.session: Optional[Session] = None

    def connect(self):
        """Connect to PostgreSQL database (schema is managed by Alembic)."""
        try:
            self.session = SessionLocal()
            logging.info("Connected to PostgreSQL database")
        except Exception as e:
            logging.error(f"Failed to connect to PostgreSQL: {e}")
            raise

    def close(self):
        """Close database connection"""
        if self.session:
            self.session.close()
            logging.info("PostgreSQL database connection closed.")

    def extract_domain_from_url(self, url: str) -> str:
        """Extract domain from URL to use as source"""
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lower()
            # Remove www. prefix if present
            if domain.startswith("www."):
                domain = domain[4:]
            return domain
        except Exception:
            return "unknown"

    def batch_insert(
        self,
        rows: List[
            Tuple[str, str, str]
            | Tuple[str, str, str, Optional[str]]
            | Tuple[str, str, str, Optional[str], str]
        ],
    ) -> int:
        """
        Insert multiple rows into the job_post table.

        `rows` is an iterable of (title, full_link, content) or
        (title, full_link, content, application_url[, expiry_evidence]) tuples. Only a real
        application destination is stored; the listing page is kept in `url`
        and `source_url` so the API can distinguish the two.
        Returns number of new rows inserted.
        """
        if not self.session:
            raise RuntimeError("Database not connected. Call connect() first.")

        inserted = 0
        seen_urls: set[str] = set()
        try:
            for row in rows:
                title, link, content = row[0], row[1], row[2]
                application_url = row[3] if len(row) > 3 else None
                evidence = row[4] if len(row) > 4 else None
                link = (link or "").strip()
                if not link:
                    continue
                if link in seen_urls:
                    continue
                seen_urls.add(link)
                try:
                    # Check if job already exists
                    existing = (
                        self.session.query(JobPost).filter(JobPost.url == link).first()
                    )

                    if existing:
                        # Update last_seen timestamp
                        existing.last_seen = datetime.utcnow()
                        if evidence and not existing.expiry_observed_at:
                            existing.expiry_observed_at = existing.last_seen
                            existing.expiry_evidence = evidence
                        continue

                    # Post-processing extracts employer and location with evidence.
                    job_post = JobPost(
                        source=self.extract_domain_from_url(link),
                        url=link,
                        source_url=link,
                        application_url=(application_url or None),
                        first_seen=datetime.utcnow(),
                        last_seen=datetime.utcnow(),
                        title_raw=title or "",
                        description_raw=content or "",
                        expiry_observed_at=datetime.utcnow() if evidence else None,
                        expiry_evidence=evidence,
                    )

                    self.session.add(job_post)
                    inserted += 1

                except IntegrityError as e:
                    logging.warning(f"Duplicate job URL '{link}': {e}")
                    self.session.rollback()
                    continue
                except Exception as e:
                    logging.error(f"Error inserting job '{title}': {e}")
                    self.session.rollback()
                    continue

            # Commit all changes
            self.session.commit()
            # Avoid unbounded memory growth across many batches.
            self.session.expunge_all()
            logging.info(f"Inserted {inserted} new jobs into PostgreSQL database.")

        except Exception as e:
            logging.error(f"Batch insert failed: {e}")
            self.session.rollback()
            try:
                self.session.expunge_all()
            except Exception:
                pass
            raise

        return inserted

    def get_job_count(self) -> int:
        """Get total number of jobs in the database"""
        if not self.session:
            raise RuntimeError("Database not connected. Call connect() first.")

        try:
            count = self.session.query(JobPost).count()
            return count
        except Exception as e:
            logging.error(f"Error getting job count: {e}")
            return 0

    def get_recent_jobs(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent jobs from the database"""
        if not self.session:
            raise RuntimeError("Database not connected. Call connect() first.")

        try:
            jobs = (
                self.session.query(JobPost)
                .order_by(JobPost.first_seen.desc())
                .limit(limit)
                .all()
            )

            result = []
            for job in jobs:
                result.append(
                    {
                        "id": job.id,
                        "title": job.title_raw,
                        "url": job.url,
                        "source": job.source,
                        "first_seen": job.first_seen,
                        "organization_id": job.org_id,
                    }
                )

            return result
        except Exception as e:
            logging.error(f"Error getting recent jobs: {e}")
            return []
