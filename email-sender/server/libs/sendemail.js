import { google } from 'googleapis';
import { decrypt, encrypt } from './crypto.js';

export async function sendEmail(user, { to, subject, text }) {
  const auth = new google.auth.OAuth2(
    process.env.GOOGLE_CLIENT_ID,
    process.env.GOOGLE_CLIENT_SECRET,
    process.env.REDIRECT_URI
  );
  auth.setCredentials({
    refresh_token: decrypt(user.refreshToken),
    access_token: user.accessToken ? decrypt(user.accessToken) : undefined,
    expiry_date: user.accessTokenExpiresAt?.getTime(),
  });

  // The client refreshes an expired access token itself; save the new one
  auth.on('tokens', (tokens) => {
    if (tokens.access_token) user.accessToken = encrypt(tokens.access_token);
    if (tokens.expiry_date) user.accessTokenExpiresAt = new Date(tokens.expiry_date);
    if (tokens.refresh_token) user.refreshToken = encrypt(tokens.refresh_token);
  });

  const gmail = google.gmail({ version: 'v1', auth });

  const message = [
    `To: ${to}`,
    `Subject: =?UTF-8?B?${Buffer.from(subject).toString('base64')}?=`,
    'MIME-Version: 1.0',
    'Content-Type: text/plain; charset=utf-8',
    '',
    text,
  ].join('\r\n');

  const raw = Buffer.from(message).toString('base64url');

  try {
    const res = await gmail.users.messages.send({ userId: 'me', requestBody: { raw } });
    return res.data; // { id, threadId, labelIds }
  } finally {
    // A failed save must not report an already sent email as failed
    if (user.isModified()) await user.save().catch((err) => console.error('Token save failed:', err.message));
  }
}

export default sendEmail
