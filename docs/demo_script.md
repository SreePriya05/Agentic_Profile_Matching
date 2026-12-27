# TalentMatch AI | Recording guide

Target length is 5 minutes and 40 seconds. Keep one chat session through the recommendation. These checkpoints use the bundled fictional pool and offline mode. Cohere is optional and its wording can vary. If you use it, show the current response mode and allow a few seconds per request.

Before recording, open the app, restore the sample pool if needed, start a new search session and check that Resumes shows 100. Keep the project README open in a second window. Hide personal tabs and notifications. Never show .env.

## 0:00–0:35 | Introduce the task

Show the four metrics and the sidebar. Explain that the assistant reviews fictional resumes against a recruiter’s criteria and returns a shortlist with supporting passages. The recruiter can question, refine and review results. Point to Import documents and the two language modes.

## 0:35–1:15 | Show the graph

Open Agent workflow. Follow the first search path from intent through the job description, requirements, search, ranking and report. Explain that the human feedback interrupt waits for the next message. A thread stores messages, current and previous criteria, ranks, evidence and screening round. The sample pool uses SQLite checkpoints. Explain that Chroma and BM25 find passages and the explicit score evaluates every profile.

## 1:15–1:55 | Round one

> Find React developers with 3+ years

Show 100 screened, 34 eligible and 10 shortlisted. Open Shortlist and expand John. Point to the numbered skills and project lines. Explain that experience measures years in a role. Return to Agent workflow and show the last executed nodes. Go back to Recruiter chat.

## 1:55–2:35 | Compare and explain

> Compare top 3

> Why did John rank higher than Jane?

Read one row and its evidence. John and Jane both meet the React requirement, have at least five years in their roles and mention React in two project entries. The score ties at 100. ID determines display order. There is no demonstrated advantage for John under these criteria.

## 2:35–3:25 | Change the search

> Make TypeScript mandatory and give preference to AWS experience.

Point to required and preferred skills. There are 17 eligible applicants. Expand the changes section. John leaves the shortlist because TypeScript is undocumented. Jane now leads. Her score is lower than before because the new criteria ask for additional project evidence.

> Reduce the minimum experience to 2 years.

The sidebar preserves both skills and the AWS preference. Nineteen profiles qualify. The two newly eligible profiles do not enter the top ten.

## 3:25–4:15 | Screening questions and round two

> Generate interview questions for candidate 2.

Show that rank two now refers to Kiran Patel. Read one question aloud and identify the skill it tests.

> Deep screening

Expand Mei Smith. Her skills list includes TypeScript. The projects do not demonstrate it. Point out the verification prompt, project citations and suggested improvement.

## 4:15–5:05 | Round three

> Final recommendation

Show the summary. Four candidates receive advisory hire recommendations and six need review. Compare Jane’s project evidence with Mei’s. Explain that the score is a match to the chosen rubric, not a probability of success. Open Shortlist and download the PDF before starting another search. Show the first page and a detailed entry. The recruiter makes the final decision.

## 5:05–5:40 | Test and close

> Find Rust developers with 15 years

Show the no-match response. Open Evaluation and explain that the eight rows are reproducible offline conversation checks on the fictional pool. The test suite also covers file access, document formats, fallback, checkpoints and PDF contents. Return to chat, type **Finish** and show the completed session. End with the README and diagram.
