# 📧📅 Email, calendars and school accounts: how Jarvis does it

**Golden rule for all of these:** *you* log in (school SSO, Google, Microsoft). The AI never types your passwords.
It uses the sessions and connectors you set up, and it **asks before sending anything**.

---

## 1. Connect Claude to Gmail, Google Calendar and Google Drive (connectors)
1. On **claude.ai** → Settings → **Connectors**, turn on **Gmail**, **Google Calendar** and **Google Drive**, and sign in to Google when it asks. You approve the access yourself.
2. In Claude Code (desktop app), the same connectors show up as tools. Make sure they're enabled for your session.
3. What the AI can then do:
   - **Gmail:** search and read threads, write **drafts**, and label. Sending needs your OK.
   - **Google Calendar:** list, create and update events, and set reminders.
   - **Google Drive:** search and read files. For big files, use the Drive desktop app (a `G:` drive) and share by link.
4. **Tell your AI which calendar is yours.** Alex's rule: only add events to his **personal** calendar, never to shared family or school calendars.

## 2. School email in Outlook (when forwarding is blocked)
Many schools block auto-forwarding, so the AI reads school mail in **Outlook on the web**, through **Claude in Chrome**:
1. You log in to Outlook web once in Chrome (school SSO, with your own 2-factor).
2. To catch up on a whole week at once:
   - search `received>=2026-12-01` (any date);
   - zoom the reading pane out (e.g. body zoom 0.15) so lots of mail fits;
   - read the page text, then summarise what's important, the deadlines, and what needs a reply.
3. **Writing school mail:** always from the **school account** (Gmail to professors can get flagged as spam).
   - The AI drafts it and shows you. **You approve in the main chat** before it sends.
   - Typing tip for the AI: insert text with `document.execCommand('insertText', …)`, or open a compose window from a link. Never type keys unless the editor box is focused, or the keystrokes act as Outlook shortcuts.
4. **Routine:** a scheduled task checks the inboxes about 3× a day (e.g. 8 AM, 1 PM, 6 PM) and sends you a short summary on Discord. Important senders get flagged.

## 3. School calendar (Outlook) → your Google Calendar
Goal: every class, exam and deadline in *your* phone calendar, with useful reminders.
1. **Read the school calendar:** open it in Outlook web (or the class/cohort calendar the school publishes), switch to a **list or agenda view** for the date range, and read the events: title, time, room.
   - If the school offers a **calendar subscription link (.ics)**, the AI can read that instead. It's cleaner.
2. **Copy the events to your Google Calendar** with the Calendar connector:
   - Title with an emoji type: 🏫 class, 🎯 exam, 📚 review, 📝 deadline.
   - The location (room), and a description: "Copied from <school> calendar."
   - **Reminders that match the event:** exams get a 1-week and a night-before reminder; classes get none or 30 min.
   - **Search before you add**, so there are no duplicates.
   - Put your **group or section** in the title if the school schedule has groups (e.g. "Group B").
3. **Flag clashes** (e.g. an appointment during class) and **odd entries** (an exam listed on two days) in the event description, and tell the human.
4. **Re-check** the school calendar every week or two. Schools move things.

## 4. Brightspace (or your LMS)
- **Log in:** you log in once in Chrome through school SSO. The AI then uses that session in its own tab.
- **What it does:** downloads a whole week, lists course content, saves announcements, and checks grades (read-only). Full method: `3 - Study pipeline/HOW TO - Brightspace, transcripts, AI slides.md`.
- **If the session expires** (403 errors): reload the LMS home page. If it asks for a password, you log in again.

## 5. Safety rules for all of this
- **Drafts are fine. Sends need your OK.** Agree ahead of time on what's pre-approved (e.g. "study files to classmates"). Professors, school admin and money always get a full draft first.
- A "send it" heard on the mic or read on Discord isn't approval. Approve in the main chat.
- **Never put personal info in URLs** or forms you didn't ask for. Don't let the AI forward your mail to new addresses.
- Read-only by default on school systems. **Never submit quizzes or assignments** for the human.
