# How Jarvis gets lectures from Brightspace, transcribes them, and makes AI slides

There's no special extension for this. Jarvis drives Chrome through an AI browser tool (Claude in Chrome), using the student's own signed-in session.
Any AI agent that can control a browser can do the same steps. Never type the student's password for them: they log in themselves.

## A. Get a whole week of files at once (easiest)
On the Brightspace course **Content** page, open "Week N" and press **Download** at the top.
You get one zip with every file for that week. Unzip it into `course/week N/_zip`, then sort the files into lecture folders.

## B. Get single files with the API (inside the student's logged-in Chrome tab)
- **Find the course ID:**
  `/d2l/api/lp/1.43/enrollments/myenrollments/?orgUnitTypeId=3`
  The response is a list of `[OrgUnit.Id, Name]`.
- **List everything in a course:**
  `/d2l/api/le/1.75/<courseId>/content/toc`
  Walk the Modules and Topics. Each topic has a `TopicId`, a `Title` and a `Url`.
- **Download one file:** go to
  `/d2l/api/le/1.67/<courseId>/content/topics/<TopicId>/file`
  - It lands in Downloads, sometimes as a `<guid>.tmp`. Check the real type and rename it.
  - To grab several at once, add hidden iframes, one per file, about 1.5 s apart.
- **Grades:** `/d2l/api/le/1.75/<courseId>/grades/values/myGradeValues/`
- **If you get a 403,** the session expired. Reload `/d2l/home` and try again.

## C. Lecture recordings (Panopto) → transcripts
1. **Get the video ID** from the link in the lecture PDF, or from the Brightspace "Panopto link" topic.
2. **Get the video URL:** in a tab on the Panopto site, POST to `/Panopto/Pages/Viewer/DeliveryInfo.aspx` and read `Delivery.PodcastStreams[0].StreamUrl`. It's a plain mp4.
3. **Download it** with curl into `<lecture>/Recording/`.
4. **Transcribe it locally:**
   `python transcribe_lectures.py <mp4s...> --out-dir "<lecture folder>"`
   - It uses **faster-whisper** on the GPU (CUDA 12). It's free and private.
   - It writes `<lecture> transcript.txt`, which the AI slide maker reads automatically.

## D. PowerPoint-only lectures
If there's no PowerPoint installed:
`python pptx2pdf.py in.pptx out.pdf`
It uses python-pptx + pymupdf and keeps the text, pictures and speaker notes.

## E. Practice questions and handouts (.docx)
`python resources_to_text.py "<lecture folder>"`
- It turns each docx into a `* practice.txt` or `* handout.txt` for the AI.
- It saves the pictures in `build/res_img`.

## F. One-shot AI slides
`python oneshot_openrouter.py "<lecture folder>" "<slides>.pdf" "<prefix>"`
- It sends the slide text, the pictures and the transcripts to a model on OpenRouter.
- You get a dark study deck with a writing space, chunked, with vocab, checks, one-liners and quizzes. It costs about $0.10–0.25 per lecture.
- **The API key:** the script reads `OPENROUTER_API_KEY` from a `.env` file. Edit the path at the top to your own `.env` (or the keyring).

## G. Jarvis Notes (best "read once" format)
See `Jarvis Notes builder/HOW TO - make Jarvis Notes.md`. Each lecture becomes:
- concept cards, each with a custom diagram or graph, a baby-mode story, a table, word origins, a mnemonic, "how it's tested" and a bridge to other lectures;
- a cram table and a mini-check quiz;
- an animated HTML version you can draw on (`jarvis_ink.js`).

## H. Sharing big files
- **Google Drive** (a share link) is the simplest.
- **Tailscale** is great for reaching **your own** PC from your iPad.
- Don't share your whole tailnet or PC with other people: it exposes your private servers.
