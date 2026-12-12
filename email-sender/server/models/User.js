import mongoose from 'mongoose';

const userSchema = new mongoose.Schema({
    googleId: { type: String, required: true, unique: true },
    email: { type: String, required: true },
    name: String,
    avatar: String,
    // Both tokens are stored encrypted (see libs/crypto.js)
    accessToken: String,
    refreshToken: String,
    accessTokenExpiresAt: Date,
}, { timestamps: true });

export default mongoose.model('User', userSchema);
