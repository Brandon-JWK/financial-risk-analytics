# Financial Risk & Scenario Analytics development instructions

- Read the parent portfolio's `AGENTS.md`, `PORTFOLIO_PLAN.md`, `TECH_STACK.md`, `ROADMAP.md`, `PROGRESS.md`, `DEPLOYMENT_PLAN.md` and `DECISIONS.md` for milestones and handover. If this repository is opened alone, this file carries the project-specific instructions.
- Build and test one milestone at a time. Use PowerShell, Python 3.12, a project-local virtual environment and pinned development dependencies. Explain key calculations, assumptions and trade-offs in plain language.
- Use original logic and fictional or appropriately licensed public data. Exclude confidential MAS and Accenture material and real personal financial records. Describe scenario outputs as educational simulations.
- Keep the calculator independent of storage and presentation. PostgreSQL stores the inputs and independently calculates results. Use pgAdmin for database administration. Build Tableau, Power BI and the offline browser demo from the same verified snapshot.
- Keep secrets, generated data and the virtual environment out of Git. Record actual commands, results and blockers in the parent `PROGRESS.md` and approved decisions in `DECISIONS.md`.
- Keep the local repository separate from the portfolio root. Obtain approval before provisioning accounts, creating remotes, spending money or publishing any code, dashboard or deployment. GitHub repositories start private.
