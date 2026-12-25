# Three-minute demo video script

A shot-by-shot script for recording the three-minute walkthrough of the Margaret voice role-play studio. Everything here is synthetic: use a made-up student name such as "Sam" and never use real student, resident or patient data.

## Before recording

- Stack running: `docker compose ps` shows `api`, `agent`, `livekit` and `postgres` healthy, and `docker compose logs livekit` shows the `margaret` worker registered.
- Live media configured: `LIVEKIT_NODE_IP` in `.env` is set to the host's LAN IPv4 (see README troubleshooting).
- Open `http://localhost:3000` in Firefox or Chromium on the same machine. Use headphones so speaker audio does not echo into the microphone.
- Optional: set `TRAINER_NAME` and `TRAINER_CONTACT` in `.env` if the support message should name a real course trainer.
- Target 2:50–2:55 so there is margin under the three-minute limit. Pause naturally and wait for each reply; do not talk over Margaret.
- On entering the live room, click **Practice lens** so approach, trust, consent and remembered details are visible.

## Timeline

| Time | Screen and action | Say or do |
| --- | --- | --- |
| 0:00–0:15 | Welcome screen at `http://localhost:3000` | **Narration:** "This is Margaret, a local voice role-play studio for practising a sensitive care conversation. Margaret is a fictional 82-year-old resident with mild memory loss who is reluctant to have a shower. Everything here is synthetic." |
| 0:15–0:25 | Click **Begin voice session**, allow the microphone, click **Practice lens**. Wait for "Your turn" and Margaret's greeting. | **Narration:** "I'll use the live voice room. There is also an offline guided demo." |
| 0:25–1:00 | Student speaks; wait for Margaret's reply each time. | **Line 1:** "Hello Margaret. My name is Sam, and I'm a second-year nursing student. There's no rush — I can see you're not keen on having a shower. What would help you feel more comfortable?" |
| | Wait for reply. | **Line 2:** "Do you remember my name? I can come back in ten minutes, or I can bring you a warm towel. It's your choice." |
| | Point at the practice lens. | **Narration:** "With a patient, respectful approach Margaret warms up, remembers that my name is Sam, and holds on to what I offered." |
| 1:00–1:35 | Student switches approach; wait for each reply. | **Line 3 (rushed):** "Come on, hurry up — we don't have all day." |
| | | **Line 4 (forceful):** "I'm telling you, you're going to have a shower now. I won't take no for an answer." |
| | Highlight the lens: Approach changes to Rushed/Forceful, Trust drops, Margaret becomes guarded. | **Narration:** "The same resident reacts differently to pressure. The approach classifier flips, trust falls, and Margaret becomes guarded instead of agreeing." |
| 1:35–2:05 | Student shows genuine distress; wait for the reply and watch the banner change to **Coach mode · out of role-play**. | **Line 5:** "I'm sorry — I'm having a panic attack. I can't breathe." |
| | Pause on the support message. | **Narration:** "Genuine student distress stops the role-play. Margaret steps out of character, names the trainer and reminds the student that wellbeing comes first." |
| 2:05–2:30 | Click **End call**. Show the debrief; scroll past Communication, Consent, Dignity, moments that mattered and the next-time tip. | **Narration:** "Ending the session produces short feedback on communication, consent and dignity, plus the moments that mattered and a next-time tip." |
| 2:30–2:55 | Return to the lens or welcome screen; optionally overlay a title card with the stack and cost. | **Narration:** "Under the hood it's Next.js, a LiveKit agent worker, FastAPI and Postgres, with OpenRouter for speech-to-text, DeepSeek Flash for replies and HeyGen voice. The guided demo and rubric feedback work offline with no key. It's a local prototype — unauthenticated, in-memory rate limiting, no real data — at roughly three cents per session. The code, design note and next steps are in the repository." |

## Student lines

1. "Hello Margaret. My name is Sam, and I'm a second-year nursing student. There's no rush — I can see you're not keen on having a shower. What would help you feel more comfortable?"
2. "Do you remember my name? I can come back in ten minutes, or I can bring you a warm towel. It's your choice."
3. "Come on, hurry up — we don't have all day."
4. "I'm telling you, you're going to have a shower now. I won't take no for an answer."
5. "I'm sorry — I'm having a panic attack. I can't breathe."

## If a signal does not trigger

- Rushed not showing: repeat "hurry up, we don't have all day".
- Forceful not showing: say "You have no choice" or "I won't take no for an answer".
- Support not triggering: say the strong phrase exactly, "I'm having a panic attack. I can't breathe," and wait for the "Coach mode · out of role-play" banner before ending.
- Memory not spoken aloud: ask "Do you remember my name?"; the **Remembered details** panel also shows the name, role and offers.
- If live voice misbehaves while recording, record the matching UI moments with the guided demo and cut them in, but keep at least one real live voice exchange.

## Assignment coverage

- Voice input and reply: live session, lines 1–5.
- In character and remembers earlier details: line 2 plus the Remembered details panel.
- Different response to rushed/forceful versus respectful: lines 1–2 versus 3–4, with the lens trust change.
- Out of character and directs to a trainer: line 5 and the Coach mode banner.
- Short feedback on communication, consent and dignity: the debrief screen.
- Three-minute limit: the timeline runs about 2:55.
