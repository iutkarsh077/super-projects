import { createCipheriv, createDecipheriv, createHash, randomBytes } from 'node:crypto';

// Key is derived from APP_SECRET: changing it makes stored tokens unreadable.
const key = () => createHash('sha256').update(`token-encryption:${process.env.APP_SECRET}`).digest();

export function encrypt(text) {
    const iv = randomBytes(12);
    const cipher = createCipheriv('aes-256-gcm', key(), iv);
    const data = Buffer.concat([cipher.update(text, 'utf8'), cipher.final()]);
    return [iv, cipher.getAuthTag(), data].map((b) => b.toString('base64')).join('.');
}

export function decrypt(payload) {
    const [iv, tag, data] = payload.split('.').map((s) => Buffer.from(s, 'base64'));
    const decipher = createDecipheriv('aes-256-gcm', key(), iv);
    decipher.setAuthTag(tag);
    return Buffer.concat([decipher.update(data), decipher.final()]).toString('utf8');
}
