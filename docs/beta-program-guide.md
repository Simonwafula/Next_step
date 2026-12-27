# Beta Program Implementation Guide - B2C Freemium Model

> **Status note (2026-12-27):** This is a historical campaign playbook. The live beta
> feature is signup (`/beta.html`) with a 50-participant cap, participant progress on the
> dashboard, and admin-only metrics/roster/activity views. There is **no** confirmation
> email or WhatsApp delivery, lifecycle reminder automation, or automated lifetime-premium
> reward. Features described below such as a CV builder, interview prep, and WhatsApp job
> alerts are not live. See `docs/feature-review.md` and `docs/user-guide.md` for current
> behavior.

## Overview

The Early Access Program tests our B2C freemium model with 50 working professionals.

**Goal:** Prove 20%+ conversion from free trial to paid subscription (KES 200-300/month).

---

## Professional Recruitment (Days 1-7)

### Target Audience
- Working professionals (1-10 years experience)
- Earning KES 40K+ per month (can afford KES 200-300/month)
- Looking to switch jobs or advance careers
- Mix of industries (tech, finance, marketing, sales, operations)

### Recruitment Channels

#### 1. LinkedIn Outreach (Primary Channel)
**Initial Outreach Message:**
```
Hi [Name],

I see you're a [Job Title] at [Company]. I'm launching Kenya's first AI-powered career intelligence platform and looking for 50 professionals to test it.

What you get (30-day free trial):
📊 Real-time salary data for your role
🤖 AI career advisor (personalized recommendations)
🛠️ Premium tools (CV builder, interview prep, application tracker)

After trial: KES 200/month (50% founding member discount, regular KES 400)

Interested? Takes 2 mins: https://nextstep.co.ke/beta

Limited to 50 early access members.
```

**Follow-up Message (if no response after 48 hours):**
```
Quick follow-up - only 12 spots left for NextStep early access.

If you're thinking about your next career move, this will help:
• See what others in your role are earning
• Get personalized career path recommendations
• Track applications in one place

30 days free, then KES 200/month (less than 1 lunch out).

Join here: https://nextstep.co.ke/beta
```

#### 2. Professional WhatsApp Groups
Target groups:
- Industry professional groups (e.g., Kenya Marketing Society, Tech Community Kenya)
- Alumni groups (especially those 3-10 years out)
- Professional networking groups
- Company alumni groups (ex-Safaricom, ex-KCB, etc.)

**Pro Tip:** Join groups first, participate for a few days, then share your platform.

#### 3. Twitter/X Outreach
**Tweet Template:**
```
🚀 Launching Kenya's first AI career intelligence platform.

Looking for 50 professionals to test it (30 days free):
• Real-time salary data
• AI career advisor
• Premium job search tools

Early access = KES 200/month forever (50% off)

Apply: https://nextstep.co.ke/beta

#KenyaJobs #CareerGrowth
```

#### 4. Campus Posters/Flyers (If Allowed)
**Headline:**
```
GET EXCLUSIVE VIP ACCESS TO KENYA'S SMARTEST JOB PLATFORM
(Free Lifetime Premium - 50 Spots Only)
```

**QR Code:** Links to beta signup page

---

## Onboarding Flow

### Day 0: Signup
1. Student fills form at `/beta` page
2. System sends welcome email + WhatsApp message
3. WhatsApp message contains login link

**Welcome WhatsApp:**
```
🎉 Welcome to NextStep Beta, [Name]!

You're 1 of 50 students in our VIP pilot program.

🔗 Your Login Link:
https://nextstep.co.ke/login?beta=[ID]

📝 Quick Start (2 mins):
1. Click link above
2. Complete your profile
3. Try searching: "I studied economics"
4. Save jobs you like

🎁 Your Reward:
Use the platform for 30 days → Get lifetime premium access (FREE forever) + priority support

❓ Need help? Reply to this message anytime.

Let's find your next opportunity! 🚀
```

### Day 1-2: Activation
**Goal:** Get student to log in and complete profile

**Reminder (if not activated after 3 days):**
```
Hey [Name]! 👋

You signed up for NextStep Beta but haven't logged in yet.

Don't miss out on:
✅ Lifetime premium access (free forever)
✅ Smart job search tool
✅ WhatsApp job alerts

Login now: https://nextstep.co.ke/login?beta=[ID]

(Only takes 2 mins to set up your profile)
```

### Week 1: Engagement
**Goal:** Get student to search, save, and apply to jobs

**Engagement Nudge (sent via WhatsApp):**
```
Hi [Name]! 📊

Quick update: 12 new jobs match your profile this week!

Top matches:
• [Job Title 1] at [Company] - Nairobi
• [Job Title 2] at [Company] - Remote
• [Job Title 3] at [Company] - Kisumu

🔍 View matches: https://nextstep.co.ke/search

Keep exploring - you're building great career momentum! 💪
```

### Week 2-4: Sustained Use
**Goal:** Keep student active (weekly check-ins)

**Weekly Update:**
```
📈 Your NextStep Weekly Recap:

✅ [X] jobs viewed
✅ [X] jobs saved
✅ [X] applications sent

🎯 [X] days until lifetime premium access!

New this week: [X] fresh opportunities in your field.

Search now: https://nextstep.co.ke/search
```

### Day 30: Completion
**Goal:** Activate lifetime premium access, collect testimonial

**Completion Message:**
```
🎉 Congratulations, [Name]!

You completed the NextStep Beta Program!

🔓 Your account is now LIFETIME PREMIUM (free forever).
✨ All features unlocked - priority support, advanced job matching, and more!

Quick favor: Can you share your experience in 1-2 sentences? Your feedback helps us improve and secure funding for more students.

Reply here or email: hello@nextstep.co.ke

Thank you for being part of our journey! 🚀
```

---

## Tracking & Metrics

### Key Metrics to Track

**Funnel Metrics:**
1. Signups: [X]/50
2. Activated (logged in): [X] ([X]%)
3. Profile Complete: [X] ([X]%)
4. First Search: [X] ([X]%)
5. First Application: [X] ([X]%)

**Engagement Metrics:**
- Average jobs viewed per user
- Average applications sent per user
- Weekly active users
- Time to first application

**ROI Metrics (for university pitch):**
- Overall engagement rate: [X]%
- Students who found jobs: [X]
- Average time saved per job application: [X] mins
- Student satisfaction score: [X]/5

### Admin Dashboard
View metrics at: https://nextstep.co.ke/beta-admin

**Key Views:**
1. **Overview:** Total signups, activation rate, engagement rate
2. **Funnel:** Visual conversion funnel (signup → activation → profile → search → apply)
3. **University Breakdown:** Signups by university
4. **User Table:** Recent signups with status and activity

---

## Success Criteria

**Pilot is successful if:**
- ✅ 20%+ conversion rate (10+ out of 50 professionals convert to paid)
- ✅ 60%+ activation rate (30+ professionals log in and use features)
- ✅ KES 2,000-3,000 MRR after 30 days (10 paid x KES 200-300/month)
- ✅ 5+ testimonials highlighting ROI/value
- ✅ Average engagement score 60%+ (proves product-market fit)

**If we hit these metrics, we have a viable B2C business:**
> "20% conversion = KES 2K MRR per 50 signups. Scale to 1,000 users = KES 40K MRR. 10,000 users = KES 400K MRR (~$3K USD). Kenya has 2M+ working professionals - huge addressable market."

---

## Troubleshooting

### Low Signup Rate
**Problem:** < 20 signups after 7 days
**Solution:**
- Increase LinkedIn outreach (target 200+ messages)
- Post in 10+ professional WhatsApp groups
- Offer extended free trial (45 days instead of 30)
- Add referral bonus (refer a friend, get 1 month free)

### Low Activation Rate
**Problem:** < 50% of signups log in
**Solution:**
- Send more aggressive reminders (Day 1, Day 3, Day 5)
- Call students directly (if < 10 signups)
- Add WhatsApp group for beta users (community engagement)

### Low Engagement Rate
**Problem:** Users log in but don't use platform
**Solution:**
- Gamification (leaderboard: "Top 10 users get special recognition + feature requests")
- Daily WhatsApp nudges with specific job recommendations
- 1-on-1 concierge onboarding (schedule Zoom calls)

### Job Quality Issues
**Problem:** Users complain "no relevant jobs"
**Solution:**
- Expand scraping sources immediately
- Manually curate 50 high-quality entry-level jobs
- Add international remote jobs (Upwork, Remote.co)

---

## Scaling Plan (After Pilot Success)

### Growth Metrics to Track
1. **Customer Acquisition Cost (CAC):**
   - How much does it cost to acquire 1 paid user?
   - Target: < KES 500 per paid user
   - Channels: Organic (LinkedIn, Twitter), Paid (Facebook, Google Ads)

2. **Lifetime Value (LTV):**
   - Average subscription length: 12 months = KES 2,400-3,600
   - Target: LTV > 3x CAC (KES 1,500 CAC → KES 4,500+ LTV)

3. **Churn Rate:**
   - % of users who cancel after 1st month
   - Target: < 20% monthly churn

### Scaling Strategy
**Month 1-2 (Beta):** 50 users, 20% conversion = 10 paid = KES 2K MRR
**Month 3-4:** Open signups, 200 users, 15% conversion = 30 paid = KES 6K MRR
**Month 5-6:** Start ads, 500 users, 12% conversion = 60 paid = KES 12K MRR
**Month 7-12:** Scale ads, 2,000 users, 10% conversion = 200 paid = KES 40K MRR

**Burn KES 50K-100K on ads in months 7-12 to reach KES 40K MRR.**

---

## Timeline Summary

| Day | Action | Owner | Status |
|-----|--------|-------|--------|
| 1-2 | Build beta signup page + API | Dev | ✅ Done |
| 1-2 | Launch recruitment (WhatsApp blasts) | Marketing | Pending |
| 3-7 | Onboard first 20 students | Team | Pending |
| 8-14 | Monitor engagement, send nudges | Team | Pending |
| 15-30 | Sustain engagement, collect testimonials | Team | Pending |
| 30+ | Deliver rewards, analyze metrics | Team | Pending |
| 31-35 | Build pitch deck + case study | Marketing | Pending |
| 36-40 | Schedule university meetings | Sales | Pending |

---

## Support & Contacts

**Beta Program Lead:** [Your Name]
**Email:** hello@nextstep.co.ke
**WhatsApp:** +254700000000

**Admin Dashboard:** https://nextstep.co.ke/beta-admin
**API Docs:** https://nextstep.co.ke/docs

**Slack Channel:** #beta-program (for internal team coordination)

---

**Last Updated:** 2026-02-14
**Version:** 1.0
