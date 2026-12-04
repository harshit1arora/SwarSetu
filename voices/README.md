# SwarSetu speech assets

The application plays its own sandbox dialogue and translations as prerecorded synthesized audio. The recordings contain no customer conversations. Variable receipt and case characters are joined locally, and input microphone recordings are not used for generation. The catalog specifies the approved sentences and placeholder types. WAV clips are mono 16 kHz PCM. Replay uses waveform overlap to slow the recording without shifting the speaker’s pitch.

English: Neerja; Hindi and Hinglish: Swara; Gujarati: Dhwani; Marathi: Aarohi; Tamil: Pallavi; Telugu: Shruti; Kannada: Sapna; Malayalam: Sobhana; Bengali: Tanishaa. These Microsoft neural voices were used to synthesize the prepared application text.

Assamese, Odia and Punjabi use Meta's Massively Multilingual Speech (MMS) checkpoints, respectively [asm](https://huggingface.co/facebook/mms-tts-asm), [ory](https://huggingface.co/facebook/mms-tts-ory) and [pan](https://huggingface.co/facebook/mms-tts-pan). The upstream model cards specify CC BY-NC 4.0. These voices are included for the noncommercial sandbox demonstration; review model and service terms before a commercial deployment. Model weights are not included in this package.

The application does not need a speech service account or voice-model download at runtime. To regenerate clips after editing the catalog, the optional build tools use edge-tts, miniaudio, scipy, numpy, requests, transformers and PyTorch. Run tools/fetch_voice_models.py for the pinned MMS checkpoints and tools/render_prompts.py with edge or mms for the chosen bank.
