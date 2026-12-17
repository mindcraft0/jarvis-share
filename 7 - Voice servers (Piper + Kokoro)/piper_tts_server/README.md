# Piper TTS Server

A simple FastAPI wrapper for the Piper Text-to-Speech engine. This allows the Chat4 Extension to use high-quality local voices.

## Prerequisites

1. **Python 3.9+** installed.
2. **Piper Executable**: Ensure `piper.exe` is in this folder or in your Windows PATH.
3. **Voices**: Place your `.onnx` and `.onnx.json` voice files in the `voices/` folder.

## Setup

1. Open a terminal (PowerShell or CMD) in this folder.
2. Install the required Python packages:
   ```powershell
   pip install fastapi uvicorn pydantic
   ```

## How to Start

Run the server using Python:
```powershell
python -m uvicorn piper_server:app --host 127.0.0.1 --port 5002
```

The server will start at `http://127.0.0.1:5002`.

## Connecting to Chat4 Extension

1. Open the **Chat4 Extension Settings**.
2. Go to the **Text-to-Speech (TTS)** section.
3. Set **TTS Provider** to `Piper (Local Server)`.
4. Set **Piper Endpoint** to `http://127.0.0.1:5002/api/tts`.
5. Click any volume icon in the chat to hear the voice!

## Troubleshooting

- **Model Not Found**: Ensure your `.onnx` file is inside the `voices` folder.
- **Piper Error**: Ensure `piper.exe` is present. You can download it from the [Piper GitHub releases](https://github.com/rhasspy/piper/releases).
- **CORS Errors**: The server is configured to allow all origins (`*`), but ensure no firewall is blocking port 8000.
