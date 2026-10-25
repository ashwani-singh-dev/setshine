# Troubleshooting

Start with `make doctor`, or open Settings › Diagnostics. Both show what's installed, running and permitted, plus recent warnings with secrets and content redacted.

| Symptom | Likely cause | Fix |
|---|---|---|
| "Setshine can't reach Ollama." | The Ollama app isn't running | Open Ollama, then try again |
| "qwen3.5:9b isn't installed in Ollama." | Model not pulled | `ollama pull qwen3.5:9b`, or Settings › AI Models › Install |
| First reply after a while takes ~5 s | Ollama unloaded the idle model | Expected (cold load 4.9 s). Raise `llm.ollama.keep_alive` to keep it loaded; it uses 8.5 GB. |
| "Setshine can't hear you. Microphone access is off." | The terminal app or Setshine isn't allowed to use the mic | System Settings › Privacy & Security › Microphone. Enable the app you launch Setshine from. |
| Warning: the microphone is sending only silence | macOS is blocking access, or another app holds the mic | As above; `make audio` confirms |
| Your first word is cut off with AirPods or earbuds | The headset switches to call mode when the mic opens | Settings › Voice › Microphone → MacBook's built-in mic |
| Setshine's voice sounds muffled while listening | Same Bluetooth call-mode switch | As above |
| Setshine interrupts itself through the speakers | Echo louder than expected | Use headphones, lower the volume, reduce Interruption sensitivity, or choose "Only with ⌥Space" |
| It doesn't notice you interrupting | You speak quietly compared to the reply | Speak up or closer, raise sensitivity, or press ⌥Space |
| Replies take ~3 s to start after you stop talking | Speech recognition (auto-detect) dominates | Fix the language in Settings › Voice (about 1.2 s faster), or use a smaller Whisper model |
| English speech transcribed in Devanagari | Language fixed to Hindi | Set Language to Auto-detect or English |
| "Kokoro's voice files aren't downloaded." | Models missing | `make models` |
| The voice switches between two speakers mid-reply | Mixed Hindi and English sentences use the Hindi voice for Devanagari | Pick Hindi and main voices you like together in Settings › Voice |
| "Setshine's interface hasn't been built yet." | No UI build | `make ui` |
| Cloud model shows "Not configured" | No key, local-only mode on, or provider not allowed | Add the key, then allow the provider in Settings › Privacy |
| "Your … account is out of credit." | Provider billing | Check your plan with the provider |
| Settings were reset | `settings.json` couldn't be read | The old file is kept as `settings.invalid.json` in the data folder |
| ⌥Space does nothing outside Setshine | The shortcut is off, or another app owns ⌥Space | Settings › Voice › Talk from any app; Diagnostics shows "Taken by another app" if so |
| "Setshine can't find its Python environment." when opening the app | The installed runtime was removed | Run `make install-app` again in the source folder |
| The app behaves like an older version | It runs its own installed copy | Quit Setshine, then `make install-app` |
| `npm run build` hangs with no output | Vite's default config loader stalled (seen once on this Mac) | The scripts already use `--configLoader runner`; run `npm run build`, not `npx vite build` |
| "Brave Browser doesn't let Setshine run page actions yet." | The browser's JavaScript-from-Apple-Events setting is off | Chromium browsers: View › Developer › Allow JavaScript from Apple Events. Safari: Develop › Allow JavaScript from Apple Events. Automation › Browser shows the exact step for your browser. |
| "Setshine isn't allowed to control …" | Automation permission was declined | System Settings › Privacy & Security › Automation → Setshine → enable the browser. The error's button opens the pane. |
| Browser control acts on the wrong window | It acts on the front tab of the front window | Bring the right tab to the front, or ask Setshine to open the page first |
| "Bluetooth didn't answer." | macOS is waiting for you to answer its Bluetooth permission prompt | Answer the prompt, or allow Setshine in Privacy & Security › Bluetooth |
| No keyboard light or brightness control in Automation | This Mac (or display) doesn't expose it | Expected on external displays and Macs without a keyboard backlight |
| The glow around the screen is distracting | The on-screen indicator | Automation › While Setshine works › turn it off. The Stop button goes with it; Esc still stops replies in the Setshine window. |
| `setshine chat` works but the window is blank | WebKit couldn't load the UI | Run `uv run setshine --debug` and check the log in `logs/setshine.log` |

## Logs and data

- Logs: `~/Library/Application Support/Setshine/logs/setshine.log` (no conversation text).
- Start fresh without touching your data: `SETSHINE_HOME=/tmp/setshine-test uv run setshine`.
- Reset everything: quit Setshine, delete `~/Library/Application Support/Setshine`, and remove the keys with `security delete-generic-password -s com.example.setshine -a <provider>`.
