import gradio as gr
from huggingface_hub import hf_hub_download
from llama_cpp import Llama

# Hugging Face Hub પરથી તમારું GGUF મોડેલ ડાઉનલોડ કરો
model_path = hf_hub_download(
    repo_id="Ansh2203/api-contract-guardian-model-GGUF",
    filename="Llama-3.2-3B-Instruct.Q4_K_M.gguf",
)

# CPU પર મોડેલ લોડ કરો
llm = Llama(model_path=model_path, n_ctx=2048, verbose=False)

def predict(diff, ts):
    if not diff.strip() or not ts.strip():
        return "કૃપા કરીને Backend Diff અને Frontend TypeScript Code બંને દાખલ કરો."

    messages = [
        {
            "role": "system",
            "content": "Analyze the backend API change and update the frontend TypeScript interface and fetch logic to prevent breaking changes.",
        },
        {
            "role": "user",
            "content": f"BACKEND DIFF:\n{diff.strip()}\n\nFRONTEND CODE:\n{ts.strip()}",
        },
    ]

    response = llm.create_chat_completion(
        messages=messages,
        max_tokens=300,
        temperature=0.1,
    )
    return response["choices"][0]["message"]["content"].strip()

demo = gr.Interface(
    fn=predict,
    inputs=[
        gr.Textbox(
            lines=8,
            label="Backend API Diff",
            placeholder="- user_name: string\n+ fullName: string",
        ),
        gr.Textbox(
            lines=8,
            label="Frontend TypeScript Code",
            placeholder="interface User { user_name: string; }",
        ),
    ],
    outputs=gr.Textbox(lines=10, label="Guardian Analysis & Fixed Code"),
    title="API Contract Guardian",
    description="Detect backend API breaking changes and auto-fix TypeScript frontend code.",
)

demo.launch()
