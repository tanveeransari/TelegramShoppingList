# TelegramShoppingList (EC2 deploy)

## Prereqs
- Create a new Telegram bot token in BotFather (don’t hardcode it in code).
- This bot uses **long polling**, so you only need inbound **SSH (22)** to the instance.

## Deploy on an Amazon Linux EC2 instance

### 1) Install dependencies
```bash
# Amazon Linux 2
sudo yum update -y
sudo yum install -y python3 git

# Amazon Linux 2023
# sudo dnf update -y
# sudo dnf install -y python3 python3-venv git
```

### 2) Copy code onto the instance
Option A (git):
```bash
git clone <your-repo-url> TelegramShoppingList
cd TelegramShoppingList
```

Option B (SCP from your laptop):
```bash
scp -r TelegramShoppingList ec2-user@<EC2_PUBLIC_IP>:/home/ec2-user/
```

### 3) Create venv + install packages
```bash
cd TelegramShoppingList
python3 -m venv .venv
. .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
```

### 4) Create a persistent DB directory
```bash
sudo mkdir -p /var/lib/telegram-shopping-list
sudo chown -R ec2-user:ec2-user /var/lib/telegram-shopping-list
```

### 5) Run once manually (sanity check)
```bash
export TELEGRAM_BOT_TOKEN="PASTE_YOUR_TOKEN_HERE"
export SHOPPING_DB_PATH="/var/lib/telegram-shopping-list/shopping.db"
python bot.py
```

## Run 24/7 with systemd

### 1) Create env file
```bash
sudo nano /etc/telegram-shopping-list.env
```
Put:
```bash
TELEGRAM_BOT_TOKEN=PASTE_YOUR_TOKEN_HERE
SHOPPING_DB_PATH=/var/lib/telegram-shopping-list/shopping.db
```
Lock it down:
```bash
sudo chmod 600 /etc/telegram-shopping-list.env
```

### 2) Create service file
```bash
sudo nano /etc/systemd/system/telegram-shopping-list.service
```
Paste (update `User=` and paths if you deploy elsewhere):
```ini
[Unit]
Description=Telegram Shopping List Bot
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=ec2-user
WorkingDirectory=/home/ec2-user/TelegramShoppingList
EnvironmentFile=/etc/telegram-shopping-list.env
ExecStart=/home/ec2-user/TelegramShoppingList/.venv/bin/python /home/ec2-user/TelegramShoppingList/bot.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

### 3) Start + enable
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now telegram-shopping-list
```

### 4) Logs
```bash
journalctl -u telegram-shopping-list -f
```
