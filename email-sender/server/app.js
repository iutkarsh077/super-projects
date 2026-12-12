import 'dotenv/config'
import express from "express";
import cookieParser from 'cookie-parser';
import passport from 'passport';
import cors from "cors";
import "./libs/passportconfig.js";
import requireAuth from './libs/requireAuth.js';
import jwt from "jsonwebtoken";
import sendEmail from "./libs/sendemail.js"
import { connectDB } from "./libs/db.js";
import User from "./models/User.js";

const app = express()
const port = 4000;
const router = express.Router();

const cookieOptions = {
    httpOnly: true,
    sameSite: 'lax',
    secure: process.env.NODE_ENV === 'production',
    maxAge: 7 * 24 * 60 * 60 * 1000,
    path: '/',
};

app.use(express.json());
app.use(cookieParser());
app.use(cors({
    credentials: true,
    methods: ["GET", "POST", "PUT", "PATCH", "DELETE"],
    origin: ["http://localhost:3000"]
}));
app.use(passport.initialize());
app.use(router);

router.get('/auth/google', passport.authenticate('google', { scope: ['profile', 'email', 'https://www.googleapis.com/auth/gmail.send'], session: false, prompt: 'consent', accessType: 'offline' }));

router.get('/auth/google/callback', passport.authenticate('google', {
    session: false,
    failureRedirect: `${process.env.LOCAL_AUTHORIZED_URL}/login?error=auth_failed`,
}),
    (req, res) => {
        const token = jwt.sign({ sub: req.user.id, email: req.user.email },
            process.env.APP_SECRET,
            { expiresIn: '7d' });

        res.cookie('token', token, cookieOptions);
        res.redirect(`${process.env.LOCAL_AUTHORIZED_URL}`);
    }
);


router.post('/send-email', requireAuth, async (req, res) => {
    const { to, subject, text } = req.body;

    if (!to || !subject || !text) return res.status(400).json({ error: 'to, subject, text required' });
    if (/[\r\n]/.test(to)) return res.status(400).json({ error: 'Invalid recipient' });


    try {
        const user = await User.findById(req.auth.sub);
        if (!user?.refreshToken) return res.status(401).json({ error: 'Please sign in with Google again' });

        const result = await sendEmail(user, { to, subject, text });
        res.json({ ok: true, messageId: result.id });
    } catch (err) {
        console.error(err.message);
        res.status(502).json({ error: 'Failed to send email' });
    }
});

router.get("/me", requireAuth, async (req, res) => {
    console.log(req.auth);
    return res.status(201).json({ message: "Got the user", data: req.auth });
})

// Accept requests only once the database is reachable
try {
    await connectDB();
} catch (err) {
    console.error('MongoDB connection failed:', err.message);
    process.exit(1);
}

app.listen(port, () => {
    console.log(`Server is running at ${port}`)
})