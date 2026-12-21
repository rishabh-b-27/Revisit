# Revisit online

Built by [Rishabh Bhardwaj](https://github.com/rishabh-b-27). [Open the site](https://revisit-deal-radar.comfymochi4.chatgpt.site/).

The public demo works anonymously. Sign in through ChatGPT to create a personal watchlist. Deal data is stored as JSON in D1 under the stable site-specific user ID, with a revision check on writes. The hosted prototype relies on Sites to supply trusted identity headers. Never expose the Worker directly on an origin that accepts client-supplied identity headers. Use fictional data only.

Run these checks from this folder with Node 24.

    node build.mjs
    node scripts/validate-artifact.mjs
    node test.mjs

The source archive omits the live project ID. A deployment needs a Sites project, platform authentication, the DB binding and the migration in drizzle. The hosted app is independent of the Django app. Neither credentials nor workspaces sync between them. The public Excel downloads correspond to the three fixed Meridian scenarios. Personal watchlists reprice on load and every 15 minutes while open, using the latest two NY Fed SOFR observations. The browser requests the public rate directly without credentials or deal data and tries the server if that fails. If the feed fails or is stale, the live model pauses.
