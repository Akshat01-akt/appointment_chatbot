# Deploy on one AWS server (portfolio use)

Everything runs on one EC2 machine with `deploy/aws/docker-compose.yml`: Caddy (HTTPS), website,
API, reminder worker, Postgres and Redis. **Not yet deployed or verified on AWS.**

## Cost
The AWS free plan lasts at most 6 months, or until the credits are used. A 2 GB server with disk and
public address is roughly $20 a month (estimate). Claude usage is billed separately by Anthropic.
Do this first: **Billing > Budgets**, create a budget with an email alert. Set a spending limit in the
Anthropic console too.

## 1. Server
EC2 > Launch instance, region **Asia Pacific (Mumbai)**:
- Ubuntu Server 24.04 LTS, type `t3.small`, 30 GB gp3 disk
- Create a key pair and keep the `.pem` file private
- Security group: port 22 from **My IP** only; ports 80 and 443 from anywhere. Nothing else.

Then allocate an **Elastic IP** and associate it, so the address survives a restart.

## 2. DNS (Cloudflare)
Add an `A` record for your domain pointing to the Elastic IP, proxy **off** ("DNS only"), so Caddy can
get its certificate.

## 3. Install
    ssh -i your-key.pem ubuntu@<elastic ip>
    sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
    echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
    curl -fsSL https://get.docker.com | sudo sh
    sudo usermod -aG docker ubuntu && exit

The swap file stops the website build running out of memory.

## 4. Run
Log in again, then:

    git clone -b clinic-roles-access https://github.com/Akshat01-akt/appointment_chatbot.git
    cd appointment_chatbot/deploy/aws
    cp env.example .env && chmod 600 .env && nano .env      # use new keys and passwords
    docker compose up -d --build
    docker compose ps
    docker compose logs -f caddy api                        # Ctrl+C to stop watching

A private repository asks for a GitHub token in place of a password.

## 5. First use
Open `https://<your domain>`, register with a new password, verify with the emailed code, add doctors
and publish the receptionist.

## Update, back up, stop
    git pull && docker compose up -d --build
    docker compose exec -T db pg_dump -U receptionist ai_receptionist > backup.sql

Before the 6 months end: record a demo video, take a backup, then **terminate the instance and
release the Elastic IP** (both can bill after the free plan).

## Known limits
- All visitors share one rate limit, because the API sees the website container's address.
- One server: no automatic backups and no redundancy.
- Push notifications, phone calls and speech services are off.
