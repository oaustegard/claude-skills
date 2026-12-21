# Missing Information

**What Haiku 5.5 does**: It leaves missing fields empty, usually as `null`, and does not make up an
email or a phone number. The risk is a value from the wrong place: asked for a `start_date` in a
message that only said "we'd like a demo sometime in May", it answered "May" in 5 of 8 runs. Two other
messages with missing fields were right in 16 of 16.

**What to write**: What to put in an empty field, and where a value may come from. That gave 24 of 24.

```
Include every field. Use null when the message does not give a value. Take a value only from the message.
```

These were not measured:

- Define any field whose name could match something else in the text: "start_date is when the project
  starts, not the date of a demo or a call."
- If "they said they have none" and "they did not say" need different handling, name both values.

For empty or unreadable input, give the exact object to return: see
[schema-adherence](schema-adherence.md).
