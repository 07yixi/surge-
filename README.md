# surge-

## AI 分流规则（剔除 Google / Gemini）

`ai_no_google.conf`：由 Sukka 的 `ai.conf` + `apple_intelligence.conf` 合并去重，剔掉全部 Google / Gemini / DeepMind / AI Studio / NotebookLM 相关规则，其余 AIGC 与 Apple Intelligence 域名保留（38 条），每天北京时间 10:00 由 `update-ai-no-google.yml` 自动更新。

```ini
[Rule]
RULE-SET,https://raw.githubusercontent.com/07yixi/surge-/main/ai_no_google.conf,AI
```

Google / Gemini 自己的域名不在这个列表里，单独交给 `google.conf` 或 Surge 内置 `GOOGLE` 策略组，两边不会抢。手动触发更新：`gh workflow run update-ai-no-google.yml -R 07yixi/surge-`。
