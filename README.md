# bd-sms-lab

Bangladesh-এর জন্য একটি **SMS testing toolkit** — Termux-তে চলে, শুধু Python মানক
লাইব্রেরি ব্যবহার করে (কোনো `pip install` লাগে না), আর কোনো third-party endpoint অপব্যবহার
করে না।

> **English** — A Bangladesh-focused SMS *testing* toolkit: number validation & operator
> lookup, a local mock OTP server for exercising your own client, and a guarded test-SMS
> sender for numbers you own. Stdlib only, Termux friendly.

## কী কী করে

| ফিচার | বিবরণ |
|---|---|
| `check` | BD মোবাইল নম্বর যাচাই + operator শনাক্ত (GP, Robi, Airtel, Banglalink, Teletalk) |
| `lookup` | পুরো operator prefix টেবিল |
| `mock-flood` | আপনার **নিজের** OTP ক্লায়েন্ট কোড টেস্ট করার জন্য লোকাল mock server-এ flood |
| `send` | নিজের নম্বরে test SMS — আপনার নিজের provider key দিয়ে, allow-list সহ |
| `selftest` | দ্রুত চেক |

## ১. Termux-এ প্রস্তুতি

```bash
pkg update && pkg upgrade -y
pkg install -y git python
```

কোনো `pip install` লাগবে না — পুরোটা stdlib দিয়ে লেখা।

## ২. কোড আনা

```bash
git clone https://github.com/rohanbd2009/bd-sms-lab.git
cd bd-sms-lab
```

## ৩. চালানো

```bash
./run.sh check 01712345678        # নম্বর যাচাই + operator
./run.sh check 01612345678 --json
./run.sh lookup                    # prefix টেবিল
./run.sh mock-flood --count 20     # লোকাল mock OTP flood (নিরাপদ)
./run.sh selftest                  # দ্রুত চেক
```

### `check` এর আউটপুট

```
$ python main.py check 01712345678
input      : 01712345678
E.164      : +8801712345678
national   : 01712345678
operator   : Grameenphone
```

## ৪. নিজের OTP flow টেস্ট করা (mock-flood)

`mock-flood` একটা **লোকাল** HTTP server চালু করে (শুধু `127.0.0.1`) এবং সেখানে OTP
request পাঠায় — যাতে আপনার নিজের ক্লায়েন্ট কোডের body, header, retry আর rate-limit
লগ ঠিকআছে কিনা দেখতে পারেন। কোনো আসল কোম্পানির endpoint বা কোনো ব্যক্তির নম্বর এতে
সম্পৃক্ত হয় না।

```bash
./run.sh mock-flood --count 50 --interval 0.1 --port 8000
```

সাথে সাথে stats দেখতে চাইলে (আলাদা টার্মিনালে):

```bash
curl http://127.0.0.1:8000/stats
```

`--port` না দিলে random port বসবে — তখন টার্মিনালে দেখানো port-টি ব্যবহার করুন।

## ৫. নিজের নম্বরে test SMS পাঠানো

### ধাপ ১ — allow-list ফাইল

```bash
cp .allowed_numbers.example .allowed_numbers
echo "01712345678" >> .allowed_numbers   # শুধু নিজের নম্বর
```

`.allowed_numbers` ফাইলটা `.gitignore`-এ আছে, তাই commit হবে না।

### ধাপ ২ — provider key

নিজের API key নিন (Fast2SMS বা Twilio)। key দেওয়ার সময় খেয়াল রাখুন:

- `--api-key` হিসেবে দিন, অথবা `BD_SMS_API_KEY` environment variable ব্যবহার করুন

### ধাপ ৩ — পাঠান

```bash
# dry-run (ডিফল্ট) — কিছুই পাঠানো হয় না, শুধু দেখায় কী যেত
./run.sh send --to 01712345678 --message "test" --provider fast2sms --api-key YOUR_KEY

# বাস্তবে পাঠাতে
./run.sh send --to 01712345678 --message "test" --provider fast2sms --api-key YOUR_KEY --live
```

### নিরাপত্তা-বাধা (hard-coded, বন্ধ করা যায় না)

- **dry-run ডিফল্ট** — `--live` ছাড়া কিছুই পাঠানো হয় না
- **allow-list** — নম্বর না থাকলে পাঠানো হয় না
- **সর্বোচ্চ ৫টি বার্তা** এক রানে
- **সর্বোচ্চ ২ সেকেন্ড** বিরতি দুইটি বার্তার মধ্যে
- শুধু আপনার **নিজের** provider API — কোনো তৃতীয় পক্ষের endpoint অপব্যবহার হয় না

## ৬. নিজের provider যোগ করা

`providers.py`-তে `PROVIDERS` dict-এ একটা entry যোগ করুন:

```python
PROVIDERS["myprovider"] = {
    "label": "My Provider",
    "url": "https://api.example.com/send",
    "auth": "header:x-api-key",
    "fields": {"sender": "BD-SMS-LAB"},
    "docs": "https://api.example.com/docs",
}
```

এরপর `build_request()`-এর ভেতরে সেই provider-এর request বানানোর শাখা যোগ করুন।

## ৭. ফাইল কাঠামো

```
bd-sms-lab/
├── main.py                 # CLI (check / lookup / mock-flood / send / selftest)
├── bd_ops.py               # নম্বর normalize, validate, operator lookup
├── providers.py            # allow-list সহ guarded sender
├── mock_server.py          # লোকাল fake OTP server
├── tests/                  # ৩৪টি ইউনিট টেস্ট
├── .github/workflows/ci.yml
├── .allowed_numbers.example
├── run.sh
├── requirements.txt
└── LICENSE
```

## ৮. সমস্যা ও সমাধান (Troubleshooting)

| সমস্যা | সমাধান |
|---|---|
| `python: command not found` | `pkg install python` |
| `send` বলছে "target not in allow-list" | `.allowed_numbers`-এ নিজের নম্বরটি যোগ করুন |
| `--live` দিলেও কিছু যাচ্ছে না | provider key/sender id যাচাই করুন, provider-এর dashboard দেখুন |
| `mock-flood` এর পর server বন্ধ হয়ে যায় | ডিজাইন করে `127.0.0.1:PORT/stats` কল করার জন্য `--count` বাড়ান |
| Banglalink-এর operator দেখায় "Airtel / Banglalink" | ২০১৮-এর পর কিছু prefix ভাগ হয়ে গেছে — এটাই স্বাভাবিক |

## ৯. ব্যবহারের সীমা

এই টুলকে **নিজের নম্বর বা নিজের সিস্টেম যাচাই করার জন্য** বানানো। কারো অনুমতি ছাড়া
অন্যের নম্বরে বারবার বার্তা পাঠানো বাংলাদেশের ICT Act ও TRCA নিয়মের লঙ্ঘন, আর যে
কোম্পানির OTP endpoint অপব্যবহার করা হয় তার জন্যও তার প্রতিষ্ঠানের অনুমতি লাগে।
তাই allow-list ও dry-run বাধা ইচ্ছাকৃতভাবে রাখা হয়েছে।

## লাইসেন্স

[MIT](LICENSE)
