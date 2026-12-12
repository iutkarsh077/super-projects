import jwt from "jsonwebtoken";

const requireAuth = (req, res, next) => {
    try {
        const token = req.cookies?.token;

        if(!token){
            return res.status(401).json({ error: 'Invalid or expired token' });
        }

        req.auth =  jwt.verify(token, process.env.APP_SECRET);
        next();
    } catch (error) {
        res.status(401).json({ error: 'Invalid or expired token' });
    }
}

export default requireAuth;