# Output That a Program Parses

**What Haiku 5.5 does**: The JSON is right and the wrapping is not. Asked to "turn the message into JSON of
this shape", it put the result in a code fence or replied in prose in 40 of 40 runs, so a plain
`json.loads` failed every time. Keys, types and allowed values were correct for garbled text, nested
quotes and another language (24 of 24). For an empty message it wrote a sentence asking
for the message in 8 of 8 runs.

**What to write**: What reads the reply, and the object for empty input. That gave 40 of 40.

```
Your reply is parsed by a program: output the JSON object alone, with no code fence and no other text.
When the message is empty or unusable, output the same shape with nulls and an empty issues list.
```

(`issues` was the one list in that shape.)

Through the Messages API, use structured outputs (`output_config.format`), which enforce the shape, and
keep the second line, because a schema does not say what an empty message means. With thinking off, a
JSON format can make Haiku 5.5 skip a tool call that it needs, so leave thinking on when the request also has
tools ([Anthropic's guide](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-haiku-5-5#json-output-with-your-own-tools)).
