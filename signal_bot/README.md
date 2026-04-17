# Crypto Signal Bot (Binance / OKX / BingX)

Bot này quét nhiều coin trên nhiều sàn, áp dụng chiến lược mẫu **Liquidity Sweep + EMA**, rồi gửi tín hiệu qua Telegram.

## Tính năng MVP

- Quét đa sàn: `binance`, `okx`, `bingx`.
- Lọc coin theo quote (`USDT`) và volume.
- Chiến lược mẫu:
  - EMA trend (`ema_fast`, `ema_slow`)
  - Liquidity sweep (quét swing high/low rồi đóng nến reclaim/reject)
  - Volume confirmation
- Chấm điểm tín hiệu theo trọng số (confluence scoring).
- Cooldown để tránh spam tín hiệu lặp.
- Gửi Telegram hoặc in ra console.

## Cài đặt

```bash
cd signal_bot
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp config.example.yaml config.yaml
```

## Chạy bot

### Quét 1 lần

```bash
python main.py --config config.yaml --once
```

### Chạy liên tục

```bash
python main.py --config config.yaml
```

## Cấu hình Telegram

Trong `config.yaml`:

```yaml
telegram:
  enabled: true
  bot_token: "<TELEGRAM_BOT_TOKEN>"
  chat_id: "<YOUR_CHAT_ID>"
```

Nếu chưa cấu hình Telegram, bot sẽ in alert ra console.

## Lưu ý triển khai thực tế

- Nên chạy bot trên VPS Linux để ổn định 24/7.
- Nên test trước bằng paper trade.
- Đây là signal bot hỗ trợ quyết định, không phải tư vấn tài chính.
- Trước khi vào vốn thật, bạn nên backtest/forward test và tự xác thực chiến lược.
