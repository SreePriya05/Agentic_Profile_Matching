# TalentMatch AI

A local LangGraph and Streamlit demonstration with 100 fictional applicants. Use synthetic data only. Recommendations demonstrate the assignment workflow and require human review. The weights and thresholds have not been validated for employment decisions.

[Recording guide](docs/demo_script.md) / [State machine](docs/workflow.svg) / [Sample report](output/pdf/shortlist.pdf) / [Scenarios](evals/flows.json) / [Test results](evals/results.json)

![Shortlist dashboard](docs/dashboard.png)

## Run on Windows

Use Python 3.12. From the project directory, skip the first two commands if the environment is already installed.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.port 8517
```

Chroma downloads its default MiniLM model on first use unless it is cached. No LLM credentials are required. The fictional Markdown resumes are included. To regenerate them, run `python generate_resumes.py` in the activated environment. This overwrites C001.md through C100.md. Restart Streamlit after changing data.

## Optional Cohere mode

Offline is the default. Copy .env.example to .env if absent and set COHERE_API_KEY locally, or set the environment variable. Optionally specify COHERE_ENV_FILE in .env to reference an existing dotenv file. The key stays out of graph state and source control. Restart the server after changing configuration.

Select Cohere under Language mode. This sends prompts and current requirements to Cohere for structured intent and criteria extraction. Explanations use up to five selected synthetic ranking records. Interview prompts use the selected synthetic profile's skills and projects. Use fictional information only. Hosted calls may use account quota. Local logic still controls retrieval, scores, screening and recommendations. Check the sidebar after each request. Failed calls or invalid responses trigger an offline fallback warning. Review extracted criteria and generated text for mistakes.

## Import and export

Open **Import documents**. Select **Use uploaded pool** to start an offline session with up to 100 fictional resumes. **Restore sample pool** resets the thread. Text PDFs, DOCX, UTF-8 text and Markdown are supported up to 5 MB and 60,000 characters per document. Scanned images require prior OCR.

Put the name on line one, include an explicit duration like "4 years" and start project lines with "Project:". The parser takes the first duration, recognized skills anywhere and one matching role. Uploaded citations point to normalized lines under Shortlist. Expand a row for original text. Uploads use an in-memory checkpointer and ephemeral Chroma collection. Use only fictional data. With the sample pool, an uploaded job description can be sent to Cohere if selected.

Try [the sample job](docs/sample_job.txt) with **Screen this job**. Download the current shortlist as PDF or the latest response as Markdown.

## Walkthrough

1. **Find me candidates with React and 3+ years experience** screens 100 profiles, with 34 eligible and 10 shown.
2. **Compare the top 3 matches side by side** shows skills and the scoring breakdown.
3. **Why did John rank higher than Jane?** explains the ID tie-break.
4. **Make TypeScript mandatory and give preference to AWS experience** removes John and preserves the experience minimum.
5. **Reduce minimum to 2 years** expands the pool.
6. **Generate interview questions for candidate 2** uses the updated ranking.
7. **Deep screening** checks shortlisted project evidence and identifies gaps.
8. **Final recommendation** displays advisory outcomes. Download the Markdown response in the sidebar.
9. **Find Rust developers with 10 years** demonstrates no matches. **Finish** ends the thread.

Use a new session for a separate role. Each browser session gets a random thread ID. SQLite retains local checkpoints in storage/sessions.db. A fresh browser session does not automatically reopen earlier threads.

## State machine

```mermaid
flowchart TD
    A([START]) --> B[Identify intent]
    B -->|New search or refinement| C[Parse JD]
    C --> D[Extract or merge requirements]
    D -->|Valid| E[Search resumes]
    D -->|Clarify| R[Respond]
    E --> F[Rank all candidates and shortlist up to 10]
    F --> G[Generate report]
    G --> R
    B -->|Compare, explain, questions or show| H[Candidate tools]
    H --> R
    B -->|Round 2 or 3| I[Deep screening]
    I -->|Round 2| R
    I -->|Round 3| J[Advisory recommendations]
    J --> R
    R --> K[Human feedback interrupt]
    K -->|Resume with next message| B
    B -->|Finish| L([END])
```

## How it works

- `matching_agent.py` defines state, graph routing, interrupt/resume, comparison and interview prompts. The workflow trace shows completed nodes.
- `resume_tools.py` reads the controlled Markdown schema. Chroma cosine search and BM25 reciprocal rank fusion select a supporting line per candidate across 400 passages. Ranking evaluates the full pool independently of retrieval position.
- `screening.py` checks requested role, years in role and required skills first. Years in role are not years of experience with each skill. Missing evidence means unverified.
- Eligible scores use required skills (40), experience (25, capped at the greater of 5 years and the requested minimum), preferred skill coverage (15) and requested skills mentioned in projects (15). Applicable points are normalized to 100. No certification points are used. Ties use ascending ID.
- Below 65 yields a no-hire suggestion. Scores below 85 or required skills without project examples go to review. Remaining matches receive a hire suggestion.
- Offline parsing and reports use rules and templates. Separate required and preferred clauses with periods or newlines. Check the sidebar for unrecognized criteria. Complex negations and mixed changes in one sentence may be missed. Offline mode does not send prompts to Cohere.
- File operations are local replacements for the unavailable Milestone 1 code. Try `list files`, `search files React`, `read file C001`, `file info C001` and `save report`. The last command replaces reports/shortlist.md with the previous reply. File commands only access sample files and this report.

Each requested skill receives 0, 10 or 15 project points for zero, one or at least two distinct matching project lines. The project category averages these credits. These counts describe evidence in text and cannot establish proficiency.

## Verify

Run `python evaluate.py` in the activated environment to execute eight conversations, refresh Evaluation and write output/pdf/shortlist.pdf. A failed scenario returns a nonzero status. The sample flow yields 34, 17 and 19 eligible profiles in sequence. The final ten include four advisory hire recommendations and six reviews. The suite exercises the no-hire threshold separately.


Run `.\.venv\Scripts\python.exe -m pytest -q` for conversation, SQLite isolation and Streamlit tests. Run `.\.venv\Scripts\python.exe resume_tools.py` to verify applicant, passage and retrieval counts.
