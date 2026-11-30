# Shrama Swaram (శ్రమ స్వరం)

A Telugu voice record for daily-wage workers: say your work days, advances and payments, and ask "how much am I owed, and how was it calculated?". The app speaks the balance and explains it step by step (days x rate, minus advances, minus payments), so a worker can check the number instead of trusting it.

## Run
    docker compose up --build
Open http://localhost:8000 in Chrome. No API keys needed. Sample data is preloaded.
Without Docker: `pip install -r requirements.txt` then `python app.py`. Tests: `python tests.py`.

Voice uses the browser's Telugu speech recognition. Spoken replies use a Telugu voice on the device, or an internet fallback (gTTS). If speech fails, use the text box or the sample buttons.

## Demo (sample data: balance Rs 1,050)
1. "ఈ రోజు పనికి వెళ్ళాను, రోజుకు ₹600" then "అవును" -> balance Rs 1,650
2. "నా బాకీ ఎంత? ఎలా లెక్కించారు?" -> 4.5 days x Rs 500 + 4 days x Rs 600 = Rs 4,650, minus advances Rs 1,500, minus payments Rs 1,500 = Rs 1,650
3. "₹300 అడ్వాన్స్ తీసుకున్నాను" then "అవును" -> balance Rs 1,350
4. Say "రెండు కాదు, మూడు" after a work entry to correct it by voice; "వెనక్కి" undoes the last entry.

## How it works
Browser speech to text -> rule-based Telugu/English parser -> SQLite ledger (every work day stores its own rate) -> balance and explanation calculated in code -> spoken reply.
