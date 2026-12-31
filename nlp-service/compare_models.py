import json, time, urllib.request

key = next(l.split("=", 1)[1].strip().strip('"')
           for l in open(".env", encoding="utf-8-sig") if l.startswith("OPENROUTER_API_KEY="))

prompt = """Extract work tasks from this Roman Urdu / English group chat.
Reply with only a JSON list. Fields: message_number, title (short English),
assigned_to (a sender name, or null if nobody is named), deadline_words
(copied from the chat, or null), accepted (true/false).
Completed work, questions and small talk are not tasks. Never guess a name.

1. Ali: Sara yar kal tak report bhej dena
2. Sara: theek hai kar dungi
3. Ali: maine login page bana diya hai
4. Sara: koi server check kar le please
5. Bilal: main aaj API test kar leta hun
6. Ali: Bilal presentation ki slides Friday se pehle ready karni hain
7. Sara: lunch kahan karna hai?"""

for model in ["google/gemma-4-31b-it:free", "z-ai/glm-5.3:free",
              "nvidia/nemotron-3-ultra-550b-a55b:free"]:
    print("\n=====", model)
    body = {"model": model, "temperature": 0,
            "messages": [{"role": "user", "content": prompt}]}
    request = urllib.request.Request(
        "https://openrouter.ai/api/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    start = time.time()
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            reply = json.load(response)
        print(reply["choices"][0]["message"]["content"])
    except Exception as error:
        print("FAILED:", error)
    print(f"Time: {time.time() - start:.1f}s")
