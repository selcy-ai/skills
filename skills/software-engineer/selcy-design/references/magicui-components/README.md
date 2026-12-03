# Komponen Magic UI — indeks referensi lokal

64 komponen dari Magic UI (MIT, magicui.design), disimpan sebagai JSON di
folder ini. Dipakai oleh skill `selcy-design` saat membuat desain yang
harus bisa diimplementasikan — lihat bagian "Quality bar" dan "Identitas
visual" di SKILL.md, serta field **Komponen siap pakai** di
`design/NN-*.md`.

## Cara baca

Setiap file punya struktur:

```json
{
  "name": "MagicCard",
  "type": "card",
  "description": "A spotlight effect that follows your mouse cursor...",
  "metadata": { "title": "Magic Card", "author": "dillionverma", ... },
  "installation": {
    "pnpm": "pnpm dlx shadcn@latest add \"https://magicui.design/r/magic-card\"",
    "npm": "npx shadcn@latest add \"https://magicui.design/r/magic-card\"",
    "yarn": "yarn dlx shadcn@latest add \"https://magicui.design/r/magic-card\"",
    "bun": "bunx --bun shadcn@latest add \"https://magicui.design/r/magic-card\""
  },
  "props": [...],
  "usage": "..."
}
```

`installation` adalah perintah shadcn CLI resmi — jangan ditulis tangan.
Setiap URL mengikuti satu pola: `https://magicui.design/r/<slug-file>`.
Jangan menyalin perintah dari memori; ambil dari file JSON-nya.

## Kategori (field "type" di tiap file)

Daftar ini adalah **isi field `type` yang sebenarnya**, diperiksa secara
mekanis terhadap ke-64 file — bukan taksonomi fungsional. Catatan:
`type` kadang menyesatkan secara fungsional (`confetti` dan `file-tree`
ber-`type` `button`, `animated-beam` ber-`type` `input`), jadi baca
`description` dan `usage` sebelum memutuskan padanan komponen.

- **component** (50): android, animated-circular-progress-bar,
  animated-gradient-text, animated-grid-pattern, animated-list,
  animated-shiny-text, aurora-text, avatar-circles, bento-grid, blur-fade,
  border-beam, box-reveal, code-comparison, cool-mode, dock, dot-pattern,
  flickering-grid, flip-text, globe, grid-pattern, hero-video-dialog,
  hyper-text, icon-cloud, interactive-grid-pattern, iphone-15-pro, lens,
  line-shadow-text, marquee, meteors, morphing-text, number-ticker,
  orbiting-circles, particles, pointer, retro-grid, ripple, safari,
  scratch-to-reveal, script-copy-btn, scroll-based-velocity,
  scroll-progress, shine-border, sparkles-text, spinning-text, terminal,
  text-animate, text-reveal, typing-animation, warp-background, word-rotate
- **button** (10): animated-subscribe-button, confetti, file-tree,
  glow-button, interactive-hover-button, pulsating-button,
  rainbow-button, ripple-button, shimmer-button, shiny-button
- **card** (3): magic-card, neon-gradient-card, tweet-card
- **input** (1): animated-beam

File `_shimmer-duplicate.json.bak` **bukan** komponen — itu duplikat
`shimmer-button.json` yang memiliki perintah install rusak (`npx` untuk
yarn, `bun x --bun` untuk bun) dan telah dikarantina. Jangan kembalikan
tanpa membandingkan isinya terhadap `shimmer-button.json`. `GlowButton.json`
CamelCase sudah diubah menjadi `glow-button.json` (nama file harus cocok
dengan slug di URL instalasinya).

## Kapan dipakai

- Saat desain memakai efek/animasi yang punya padanan komponen siap pakai,
  sebutkan namanya di spec agar builder tidak menulis efek dari nol.
- Untuk klik "install" tetap gunakan perintah `installation` dari file JSON,
  bukan kode yang diingat.
