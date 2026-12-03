# AfiliadoPro Web - Deploy Guide

## Overview
Web application for Instagram affiliate automation with:
- User authentication (login/register)
- Product management (CRUD)
- Analytics dashboard
- Instagram webhook integration
- Auto-responder for comments (DM-first workflow: private reply → like + public reply)
- Post scheduling with background scheduler
- SquareCloud deployment

## Local Development

### Installation
```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# or
venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env with your configuration

# Create database
python -c "from app import init_db; init_db()"

# Run development server
python app.py
```

### Access
- Dashboard: http://localhost:5000/dashboard
- Products: http://localhost:5000/products
- Comments: http://localhost:5000/comments
- Settings: http://localhost:5000/settings
- Analytics: http://localhost:5000/analytics

## Deploying to SquareCloud

### 1. Create .env file
Create a `.env` file with:
```bash
SECRET_KEY=your-secret-key-here
FLASK_DEBUG=0
INSTAGRAM_ACCESS_TOKEN=your_token
META_ACCESS_TOKEN=your_meta_access_token
META_APP_SECRET=your_app_secret
META_VERIFY_TOKEN=afiliadopro_webhook
INSTAGRAM_BUSINESS_ID=your_business_id
FACEBOOK_PAGE_ID=your_page_id
```

### 2. Upload to SquareCloud
- Upload all files to your SquareCloud application
- SquareCloud will automatically detect it's a Python app
- The `Procfile` will be used for deployment

### 3. Configure Webhook on Instagram
1. Go to [Meta Developer Dashboard](https://developers.facebook.com/)
2. Select your app
3. Add Instagram Basic Display or Instagram Graph API
4. Configure webhook URL: `https://your-app-name.squareweb.app/webhooks/instagram`
5. Set verify token: `afiliadopro_webhook`
6. Subscribe to events: `comments`, `mentions`

## Environment Variables

| Variable | Description | Required |
|----------|-------------|----------|
| SECRET_KEY | Flask secret key for sessions | Yes |
| INSTAGRAM_ACCESS_TOKEN | Instagram Graph API access token | Yes |
| META_ACCESS_TOKEN | Facebook/Meta access token | Yes |
| META_APP_SECRET | App secret for webhook verification | Yes |
| META_VERIFY_TOKEN | Token to verify webhook | Yes |
| INSTAGRAM_BUSUSIC_ID | Your Instagram Business Account ID | Yes |
| FACEBOOK_PAGE_ID | Associated Facebook Page ID | Yes |
| FLASK_DEBUG | Enable debug mode (0/1) | No |

## Auto Responder Workflow (DM-First)

The auto-responder follows this workflow:

1. **Comment received** → Webhook triggers `/webhooks/instagram` POST endpoint
2. **Keyword detection** → Checks if comment contains trigger words (QUERO, LInk, GOSTARIA, etc.)
3. **DM sent first** → Private reply with product link via Instagram DM
4. **Comment liked** → Like the comment via Instagram Graph API
5. **Public reply** → Send public response with random template

### Configuring Auto Responder
Go to `/settings` → `Automação` tab:
- Enable/disable auto-responder
- Configure keywords (comma-separated)
- Add public response templates (one per line, randomly selected)
- Add private reply templates (one per line, randomly selected)
- Set default message for non-keyword comments

## Post Scheduling

The background scheduler automatically publishes posts at the configured time.

### How It Works
1. Posts are stored in the `posts` table with `scheduled_at` timestamp
2. Background scheduler runs every 30 seconds checking for due posts
3. When a post is due, scheduler:
   - Connects to Instagram Graph API
   - Uploads and publishes the image
   - Updates the post status to `published=1`

### Configuring Post Scheduling
Go to `/settings` → `Automação` tab:
- Enable automatic publishing
- Set hour (00:00 - 23:00)
- Set minute (00, 15, 30, 45)

### Creating Scheduled Posts
Posts can be created through the products page or directly in the database:
```sql
INSERT INTO posts (product_id, caption, image_path, scheduled_at, published)
VALUES (1, 'Your caption here', '/path/to/image.jpg', '2024-01-15 14:00:00', 0);
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check (SquareCloud) |
| `/webhooks/instagram` | GET | Webhook verification |
| `/webhooks/instagram` | POST | Webhook events |
| `/webhooks/comments/pending` | GET | Get pending comments (no auth) |
| `/comments` | GET | Comment monitoring |
| `/comments/settings` | GET/POST | Auto responder config |
| `/comments/api/list` | GET | API for comment listing |
| `/stats` | GET | Dashboard stats (auth required) |

## Database Tables

- `users` - User authentication (id, username, email, password, created_at)
- `products` - Affiliate products (id, name, category, price, affiliate_link, commission, etc.)
- `sales` - Sales tracking (id, product_id, revenue, created_at)
- `comments` - Comment monitoring and responses (id, comment_id, text, post_id, replied, dm_sent, etc.)
- `posts` - Scheduled posts (id, product_id, caption, image_path, scheduled_at, published)
- `settings` - API keys and configuration (key, value)
- `notifications` - System notifications (id, username, message, is_read)
- `auto_response_config` - Legacy support for auto-responder config

## Troubleshooting

### Webhook verification fails
- Check `META_VERIFY_TOKEN` matches
- Ensure app has Instagram Graph API permissions
- Check webhook URL is accessible (use ngrok for local testing)

### DM not sending
- Verify `INSTAGRAM_ACCESS_TOKEN` is valid
- Check Instagram Business Account permissions
- Ensure "Instagram Manage Comments" permission granted
- Check Instagram account is a Business account connected to a Facebook Page

### Post scheduling not working
- Ensure `AUTO_PUBLISH_ENABLED` is set to '1' in settings
- Check `PUBLISH_HOUR` and `PUBLISH_MINUTE` are correctly configured
- Verify `INSTAGRAM_ACCESS_TOKEN` has publishing permissions
- Check scheduler is running in logs

### Database locked errors
- Ensure only one app instance is running
- Check for zombie processes: `ps aux | grep python`
- Use `PORT` environment variable for SquareCloud

### Comments not auto-responding
- Check auto-responder is enabled in settings
- Verify keywords are configured
- Check Instagram access token is valid
- Review scheduler logs for errors

## Security Notes
- API keys are stored in SQLite database (consider encrypting)
- Use environment variables for secrets
- Enable HTTPS in production
- Set `FLASK_DEBUG=0` in production
- The `/health` endpoint is public for SquareCloud monitoring

## Background Scheduler

The application includes a built-in background scheduler that:
- Runs every 30 seconds (configurable)
- Processes pending comments with auto-responder
- Publishes scheduled posts

The scheduler starts automatically when the app starts and runs in a daemon thread.

## Files Structure

```
d:/ESTUDOS/site-afiliadopro/
├── app.py                      # Main Flask application
├── run.py                      # Entry point for SquareCloud
├── requirements.txt            # Python dependencies
├── Procfile                    # SquareCloud deployment
├── .env.example               # Environment template
├── README_WEB.md              # This file
├── database/
│   └── afiliadopro.db         # SQLite database
├── routes/
│   ├── auth.py                # Authentication routes
│   ├── dashboard.py           # Dashboard routes
│   ├── products.py            # Product management routes
│   ├── analytics.py           # Analytics routes
│   ├── comments.py            # Comment automation routes
│   ├── webhooks.py            # Instagram webhook routes
│   ├── settings.py            # Settings routes
│   └── notifications.py       # Notifications routes
├── services/
│   ├── __init__.py            # Services package
│   └── scheduler.py           # Background scheduler
└── templates/
    ├── base.html              # Base template
    ├── auth/
    │   ├── login.html
    │   └── register.html
    ├── dashboard/
    │   ├── index.html
    │   └── partials.html
    ├── comments/
    │   ├── index.html
    │   └── settings.html
    ├── settings/
    │   ├── index.html
    │   ├── instagram.html
    │   ├── webhooks.html
    │   ├── automation.html
    │   └── api_keys.html
    └── ... other templates
```

## Support
For issues and feature requests, please open an issue on the project repository.