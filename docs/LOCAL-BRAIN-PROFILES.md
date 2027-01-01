# Jarvis local brain

Jarvis runs its language model directly inside its own application through the embedded llama.cpp runtime. It does not require a separate model server or desktop AI application.

## Install a model

Use the `install_local_model` tool with:
- `repo_id`: the Hugging Face repository selected by the user.
- `filename`: the GGUF file in that repository.
- `approved=true`: only after the user explicitly approves downloading the model.

Jarvis downloads the model once into its own `jarvis_models` data folder, renames the installed copy to a neutral Jarvis filename, verifies the file, and selects it. The model is not committed to GitHub or bundled into every copy of the executable.

## Run and switch

- Jarvis loads the GGUF directly using `llama-cpp-python`.
- No separate model server, API key, or paid endpoint is needed.
- Use `list_local_models` to see the models installed in Jarvis's folder.
- Use `select_local_model` to switch between them.
- The existing voice, memory, tools, project workspace, and approval settings remain shared.

## Hardware

A 4B model quantized to Q4_K_M is approximately 2.5 GB. The runtime also needs memory for the context cache and active application. Start with a moderate context length on PCs with 16 GB RAM and 6 GB graphics memory. GPU offload is optional; CPU inference remains available if the installed runtime does not include a compatible GPU backend.

## Licensing and updates

The inference runtime is open source under the MIT license. The selected model has its own model-card license and attribution requirements; check that license before redistributing model weights. Model downloads happen only after user approval.

The model's response style and Jarvis's permissions are separate. Changing the model does not grant additional access to files, accounts, devices, or external services.


## Independent Creative Brain

Creative Brain is a third, independently selectable brain alongside Jarvis and Lilbear.
It owns a separate embedded `llama-cpp-python` inference instance and uses
`jarvis_models/jarvis-creative-4b-q4_k_m.gguf`. It does not replace Jarvis's model
profile or Lilbear's routing. Select it with `switch_brain("creative")`, return
with `switch_brain("jarvis")` or `switch_brain("lilbear")`, and inspect it with
`creative_brain_status`. Its model installer requests public files anonymously
(`token=False`); no model-host account, API key, or secret is needed. Once the
weights are installed, generation runs locally in Jarvis and can work offline.
The model weights remain a separate data file and are not committed to Git.
