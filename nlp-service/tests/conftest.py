import os

# Tests never call the real AI service or use up the daily quota.
os.environ["OPENROUTER_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
