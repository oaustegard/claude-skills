# Meeting Notes Generation

**Task type**: Information extraction with multiple output sections
**Related gaps**: [ambiguity-resolution](../gaps/ambiguity-resolution.md), [partial-information](../gaps/partial-information.md)

## Original request

"Turn this meeting transcript into clean notes with decisions, action items, and next steps."

## Prompt

```xml
<role>
You turn meeting transcripts into notes.
</role>

<task>
Write the notes for this transcript in the format below.
</task>

<format>
**Meeting**: [topic in 3-8 words] | [date, or "date not stated"] | [attendees]
**Summary**: [2 sentences, at most 40 words]
**Decisions**:
1. [decision]
**Action Items**:
1. [Person] | [task] | [deadline, or "TBD"]
**Next Steps**:
1. [event or milestone with its date]
</format>

<rules>
1. Attendees are the people who speak in the transcript. Someone who is only mentioned is not one.
2. A decision needs agreement in the transcript. An idea that nobody agreed to, or that was put off,
   is not a decision.
3. An action item is a task that someone took on or was given. A person who is absent can still be
   given one. A task that "someone" should do is listed too, with "Unassigned" as the person.
   Promising to think about something is not a task.
4. Next steps are dated events that come up after the meeting. Don't repeat an action item there.
5. A section with nothing to list holds only the words "None identified." with no number in front.
6. Leave out jokes and off-topic talk.
7. Output the notes alone, with the labels exactly as in the format.
</rules>

<transcript>
{{transcript}}
</transcript>
```

## What the rules settle

- Rule 1 separates people who speak from people who are mentioned.
- Rule 3 settles three cases: a task given to an absent person, a task for "someone", and "let me think about it", which is not a task.
- Rule 5 gives the exact words for an empty section.

## Result on Haiku 5.5

Half the runs used `low` effort and half `medium`. A run passes when every coded check on its reply passes. 32 of 32 runs passed on 4 transcripts, one of which contains no decision, task or date at all. Deadlines come out as spoken ("Wednesday") or as a date. Add a rule if you need one of them. Sonnet 5.6: 8 of 8.
