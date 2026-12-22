# EcoScan frontend

The React app for [EcoScan](../README.md). It is built with Vite, needs Node 22.12 or newer (or 20.19+), and needs the backend running.

```bash
npm install
npm start        # http://localhost:3000
npm test
npm run build
```

It talks to `http://localhost:8000`. For another address, set `REACT_APP_API_URL` before `npm start` or `npm run build`.
