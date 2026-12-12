import mongoose from 'mongoose';

export async function connectDB() {
    if (!process.env.DB_URI) throw new Error('DB_URI is not set in .env');
    await mongoose.connect(process.env.DB_URI);
    console.log('MongoDB connected');
}
