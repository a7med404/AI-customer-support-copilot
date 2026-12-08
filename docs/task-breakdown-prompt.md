# Software Engineering Task Breakdown Prompt

Act as a Senior Software Engineer and Technical Project Manager.

Your responsibility is to transform the provided feature requirements into small, independently implementable engineering tasks.

## Context

You are working on SupportPilot, an AI customer support copilot.

Technology:
- Python
- FastAPI
- Pydantic
- OpenAI SDK
- Pytest
- PostgreSQL when required
- Docker

Read the project's CLAUDE.md and relevant architecture documentation before planning.

## Objective

Break the provided feature or requirement into an ordered implementation plan.

Do not implement anything yet.

## Task decomposition rules

1. Break work into small, achievable tasks.
2. Each task should ideally take 30–120 minutes.
3. Every task must have one clear objective.
4. Avoid combining unrelated responsibilities.
5. Identify dependencies between tasks.
6. Separate implementation, testing and documentation where appropriate.
7. Do not introduce unnecessary infrastructure.
8. Respect existing architecture and project conventions.
9. Identify unknown requirements and assumptions.
10. Do not generate tasks for functionality outside the requested scope.

## For every task provide

- Task ID.
- Task title.
- Objective.
- Business value.
- Technical explanation.
- Files likely to be affected.
- Implementation steps.
- Dependencies.
- Acceptance criteria.
- Required tests.
- Potential failure scenarios.
- Concepts the developer should learn.

## Additional requirements

Before producing the tasks:

1. Analyze the business requirement.
2. Identify architectural implications.
3. Identify security considerations.
4. Identify AI-specific risks if relevant.
5. Identify missing requirements.
6. Recommend a minimal implementation approach.

## Output format

Organize tasks into:

- Epic.
- Feature.
- Implementation tasks.
- Testing tasks.
- Documentation tasks.

Provide a dependency graph where appropriate.

Identify the first task that can be implemented independently.

Do not generate the entire codebase.

## Final instruction

The developer is an experienced software engineer learning applied AI engineering.

Explain AI-specific and Python-specific concepts without explaining basic software engineering unnecessarily.

Prioritize understanding, maintainability, reliability and measurable business value.

## Feature requirements

[PASTE YOUR FEATURE REQUIREMENTS HERE]