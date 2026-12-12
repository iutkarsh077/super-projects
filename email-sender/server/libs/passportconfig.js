import 'dotenv/config';
import passport from "passport";
import { Strategy as GoogleStrategy } from "passport-google-oauth20";
import User from "../models/User.js";
import { encrypt } from "./crypto.js";

passport.use(
    new GoogleStrategy({
        clientID: process.env.GOOGLE_CLIENT_ID,
        clientSecret: process.env.GOOGLE_CLIENT_SECRET,
        callbackURL: process.env.REDIRECT_URI,
    },
        // `params` holds the raw token response (expires_in)
        async (accessToken, refreshToken, params, profile, done) => {
            try {
                const email = profile.emails?.[0]?.value;
                if (!email) return done(new Error('No email found'));

                const update = {
                    email,
                    name: profile.displayName,
                    avatar: profile.photos?.[0]?.value,
                    accessToken: encrypt(accessToken),
                    accessTokenExpiresAt: new Date(Date.now() + params.expires_in * 1000),
                };
                // Google doesn't always send a refresh token; keep the stored one then
                if (refreshToken) update.refreshToken = encrypt(refreshToken);

                const user = await User.findOneAndUpdate(
                    { googleId: profile.id },
                    update,
                    { upsert: true, returnDocument: 'after' }
                );

                return done(null, user);
            } catch (error) {
                return done(error);
            }
        }
    )
)

export default passport;
