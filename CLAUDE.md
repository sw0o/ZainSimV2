# ZainSim: rules for Claude

zain clears the chat often to save context. Nothing may live only in the chat.

## At the start of every session, before any other work
1. Read `STATUS.md` (where we are, open decisions) and the newest entries of `UPDATES.md`.
2. Check `git log --oneline -5` and `git status --short`. If they disagree with `STATUS.md`, trust the code and fix the file.
3. Tell zain in one or two lines where we stopped and what is next.
Read other documents only when the task needs them: `ZAINSIM_MASTER_INSTRUCTIONS.md` (full spec and decisions), `PROJECT_STATUS.md` (counts, test results, limitations), `TESTING.md`, `QUESTION_AUTHORING_GUIDE.md`, `SCORING_SPECIFICATION.md`, `ARCHITECTURE.md`, `docs/DEVELOPMENT_JOURNAL.md`.

## While working
- After each finished step, and after each decision zain makes: update `STATUS.md`, add a dated line to `UPDATES.md`, and commit locally. Do not wait for the end of the session.
- Record unfinished work in `STATUS.md` under "In progress" with the exact file and next step, before starting anything long.
- Keep `STATUS.md` under about 100 lines. History belongs in `UPDATES.md`, newest first.

## Clearing the chat
- When context **used** reaches about 20%, save everything as above, then tell zain: "وصلنا 20%، كلشي محفوظ، سوي clear".
- Check usage with a usage tool if the session has one. If usage cannot be read, do not invent a number: suggest a clear after each large finished task.
- Never suggest clearing before the files are saved and committed. If zain asks "اسوي كلير؟", save first, then answer.

## Standing rules
- Reply to zain in Iraqi Arabic. The app and its documents stay English.
- Do not reuse `~/Desktop/ccna-assessment-lab`.
- Claim only what was run or checked. Passing tests is not the same as having looked at the screen.
- Do not start items of the improvement list until zain picks one.
- Never delete `data/`. Commits are local; there is no remote and nothing is pushed.
