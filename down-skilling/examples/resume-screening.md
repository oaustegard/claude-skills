# Resume Screening

**Task type**: Multi-criteria evaluation with structured scoring
**Related gaps**: [ambiguity-resolution](../gaps/ambiguity-resolution.md), [partial-information](../gaps/partial-information.md)

## Original request

"Screen these resumes against the job requirements and rank the candidates."

## Prompt

```xml
<role>
You score resumes against a job's requirements for a recruiter, who makes the decision.
</role>

<task>
Score every candidate on the three criteria below and list them in order.
</task>

<rules>
1. Skills, 0-3. Count the required skills that the resume names:
   all = 3, at least half = 2, at least one = 1, none = 0.
2. Experience, 0-3, from the years the resume states for the main required skill. For a job that asks
   for N years: N or more = 3, from half of N up to N = 2, under half of N = 1, no years stated = 0.
   If the job asks for 6 years, 4 years score 2 and 1 year scores 1.
3. Education, 0-2: a degree in the preferred field = 2, another degree = 1, no degree or not
   stated = 0. The level of the degree does not matter.
4. Score only what the resume says. A job title or an employer is not evidence of a skill.
   A certification counts as naming that skill. "Interested in" or "learning" a skill does not.
5. Total = skills + experience + education, out of 8.
6. Highest total first. Break ties by skills, then experience, then the order given.
7. "gap" names the required skills that are missing, or is "None". Don't mention age, gender,
   nationality, family or gaps in employment.
8. Output a JSON array alone, with no code fence:
   [{"name": str, "skills": int, "experience": int, "education": int, "total": int, "gap": str}]
</rules>

<job>
{{job_description}}
</job>

<resumes>
{{resumes}}
</resumes>
```

## What the rules settle

- Every score is a count or a threshold. Words such as "some", "most" or "mid-level" leave the model to choose.
- Rule 2 needs its worked numbers. With "at least half = 2, some = 1", Haiku scored 3 of 5 years as 0 or 1.
- The main required skill is the one that the job asks for years of. If a job names two, say which.
- "gap" in the output means missing skills.
- The thresholds are conventions: replace them with the recruiter's.

## Result on Haiku 5.5

Half the runs used `low` effort and half `medium`. A run passes when every coded check on its reply passes. 22 of 24 runs had every score, sum and position right on 3 jobs with 3-5 candidates each. Each of the two misses had one skill count off by one, so have a person check the list or run it twice and compare. Sonnet 5.6: 6 of 6. The prompt ranks for a recruiter who decides. It should not reject anyone by itself.
