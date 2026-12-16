// Synthetic test audio only: node tools/tts/say.mjs VOICE OUT.wav "TEXT"  (eSpeak NG compiled to WASM, 22.05 kHz WAV).
// Install once with: npm install --prefix tools/tts
import ESpeakNg from "espeak-ng";
import fs from "node:fs";
const [voice, out, text] = process.argv.slice(2);
const speaker = await ESpeakNg({arguments: ["-v", voice, "-s", "155", "-w", "/out.wav", text], print: () => {}, printErr: () => {}});
fs.writeFileSync(out, speaker.FS.readFile("/out.wav"));
