module.exports = {
  ci: {
    collect: {
      url: ["http://127.0.0.1:4173/"],
      numberOfRuns: 1,
      startServerCommand:
        "node ./node_modules/vite/bin/vite.js preview --host 127.0.0.1 --port 4173",
      startServerReadyPattern: "Local",
      startServerReadyTimeout: 10000,
      settings: {
        preset: "desktop",
        chromeFlags: ["--no-sandbox", "--headless"],
      },
    },
    assert: {
      assertions: {
        "categories:accessibility": ["error", { minScore: 0.95 }],
        "categories:best-practices": ["error", { minScore: 0.95 }],
        "categories:seo": ["error", { minScore: 0.9 }],
      },
    },
    upload: {
      target: "filesystem",
      outputDir: "./lighthouse-reports",
    },
  },
};
