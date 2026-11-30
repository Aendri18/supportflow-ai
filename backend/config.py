import os
from pathlib import Path
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')
OPENAI_KEY = os.getenv('OPENAI_API_KEY', '').strip()
GEMINI_KEY = os.getenv('GEMINI_API_KEY', '').strip()
PROVIDER = 'gemini' if GEMINI_KEY and not GEMINI_KEY.startswith('your_') else 'openai'
KEY = GEMINI_KEY if PROVIDER == 'gemini' else OPENAI_KEY
LIVE = bool(KEY and not KEY.startswith('your_'))
CHAT = os.getenv('GEMINI_CHAT_MODEL','gemini-3.5-flash-lite') if PROVIDER == 'gemini' else os.getenv('OPENAI_CHAT_MODEL','gpt-4.1-mini')
EMBED = os.getenv('GEMINI_EMBEDDING_MODEL','gemini-embedding-001') if PROVIDER == 'gemini' else os.getenv('OPENAI_EMBEDDING_MODEL','text-embedding-3-small')
STT = os.getenv('OPENAI_STT_MODEL','gpt-live-transcribe')
TTS = os.getenv('OPENAI_TTS_MODEL','gpt-4o-mini-tts')
THRESHOLD = float(os.getenv('GEMINI_SIMILARITY_THRESHOLD','0.60') if PROVIDER=='gemini' else os.getenv('SIMILARITY_THRESHOLD','0.60'))
ACCESS = os.getenv('DEMO_ACCESS_CODE','')
DB = os.getenv('DATABASE_PATH',str(ROOT/'local.sqlite3'))
