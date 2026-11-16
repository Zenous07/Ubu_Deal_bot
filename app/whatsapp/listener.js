/**
 * DealBot — WhatsApp Web Group Listener (whatsapp-web.js)
 * Connects locally via Chromium, scans group messages, and pipes JSON lines to stdout.
 */

const { Client, LocalAuth } = require('whatsapp-web.js');
const qrcode = require('qrcode-terminal');

const client = new Client({
    authStrategy: new LocalAuth({ dataPath: './.wwebjs_auth' }),
    puppeteer: {
        headless: true,
        args: [
            '--no-sandbox',
            '--disable-setuid-sandbox',
            '--disable-dev-shm-usage',
            '--disable-accelerated-2d-canvas',
            '--no-first-run',
            '--no-zygote',
            '--disable-gpu'
        ]
    }
});

client.on('qr', (qr) => {
    // Generate QR in terminal for initial user pairing
    console.error('[WhatsApp] Scan QR code with WhatsApp on your secondary phone:');
    qrcode.generate(qr, { small: true });
});

client.on('ready', () => {
    console.error('[WhatsApp] Client is ready and listening to group messages.');
});

client.on('authenticated', () => {
    console.error('[WhatsApp] Client authenticated successfully.');
});

client.on('auth_failure', (msg) => {
    console.error('[WhatsApp] Authentication failure:', msg);
});

client.on('message', async (msg) => {
    try {
        const chat = await msg.getChat();
        if (!chat.isGroup) {
            return;
        }

        const text = msg.body || '';
        // Only process messages with potential links
        if (!text.includes('http://') && !text.includes('https://')) {
            return;
        }

        let hasMedia = false;
        let mediaBase64 = null;
        let mimetype = null;

        if (msg.hasMedia) {
            try {
                const media = await msg.downloadMedia();
                if (media && media.mimetype && media.mimetype.startsWith('image/')) {
                    hasMedia = true;
                    mediaBase64 = media.data;
                    mimetype = media.mimetype;
                }
            } catch (err) {
                console.error('[WhatsApp] Error downloading media:', err.message);
            }
        }

        const payload = {
            platform: 'whatsapp',
            source: chat.id._serialized,
            source_name: chat.name || 'WhatsApp Group',
            text: text,
            has_media: hasMedia,
            media_base64: mediaBase64,
            mimetype: mimetype,
            timestamp: new Date().toISOString()
        };

        // Output single JSON line to stdout for Python bridge
        console.log(JSON.stringify(payload));
    } catch (err) {
        console.error('[WhatsApp] Error processing message:', err.message);
    }
});

client.initialize();
