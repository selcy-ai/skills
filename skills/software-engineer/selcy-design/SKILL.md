---
name: selcy-design
allowed-tools: Bash, Read, Grep, Glob, Write, Edit, AskUserQuestion
description: "Run /selcy-design before /selcy-implement for any feature whose spec carries a ## Design Reference. Works on one backend — Open Design via MCP (Linux daemon or Windows / VS Code / opencode), recorded once in ui-context.md. Auto-detects OS and tool availability, proposes a default, asks the engineer once per project. Either way it appends the feature's screens to the project's single design collection, resolves cross-screen inconsistencies before they reach the builder, exports the builder's -ref.html plus PNG, and writes design/NN-name.md naming screens and tokens. /selcy-design full is the batch mode: every UI feature in one chat, one review of the whole surface, for products whose data model is already stable. Pair worker with /selcy-implement for UI."
---

# selcy-design — design worker for the SELCy loop

The design half of a feature. `/selcy-sdd` writes the spec; this skill
makes the mockup the spec references; `/selcy-implement` builds from both.
Design happens **per feature, inside the loop** — never all screens upfront,
because a mockup built before any build feedback goes stale the moment a
later feature changes the data model.

## When this skill runs

Only when the feature spec carries a `## Design Reference` section. If it
does not, the feature needs no mockup and this skill is not invoked. The
orchestrator decides: it reads the spec, sees the section, and delegates
`/selcy-design NN` before `/selcy-implement NN`.

One feature per run, same rule as the builder. Never design two features in
one chat — a mistake in one must not reach the other.

## Inputs it reads

1. `context/feature-specs/NN-name.md` — the `## Design Reference` section
   names: the screens this feature needs, the breakpoints (desktop 1360,
   mobile 390, tablet 820 only when the spec asks), and any component from
   the ready-made library (see `references/` below).
2. `context/ui-context.md` — the design system: colors, typography, radius,
   component conventions. If the project has done a design kickoff, the
   tokens live here.
3. The project's single design collection — the Open Design project
   (Backend C, `projectId` recorded in `ui-context.md` and
   `design/00-kickoff.md`) or the `projectId` (backend B and C alike), appended to,
   never replaced.
4. Prior `design/NN-*.md` notes — for consistency with screens already
   designed, not for re-reading the whole history.

## The backend, and how to pick it

Skill ini punya satu backend: **Open Design via MCP** — lewat daemon Linux
(Backend C) atau lewat VS Code / opencode di Windows (Backend B).
Pilihannya **bukan manual murni, dan bukan
otomatis murni — deteksi dulu, lalu engineer konfirmasi sekali per proyek**:

1. **Deteksi lingkungan saat run** (bukan saat wawancara `/selcy-sdd`):
   - OS: `uname -s` → `Linux` / `Windows` (di Windows, ingat Git Bash
     `uname -s` melaporkan `MINGW*`/`MSYS*` — itu tetap Windows).
   - Open Design MCP: apakah tool `mcp__open_design__list_projects` (atau
     `list_skills`) tersedia di sesi ini. Di daemon Linux, path data ada di
     `/root/open-design/.od/` (home user: `~/open-design/.od/`).
2. **Usulkan default** dari tabel di bawah. Satu backend saja.
3. **Tanyakan engineer di run pertama** (satu pertanyaan, satu jawaban,
   opsi default ditandai `(recommended)`), lalu **tulis baris
   `design backend: <nilai>` ke `context/ui-context.md`**. Setelah itu
   backend tercatat — run berikutnya membaca baris itu dan tidak bertanya
   lagi. Bukan per-run, dan bukan keputusan orchestrator — orchestrator
   hanya melihat `## Design Reference` dan mendelegasikan.
4. Kalau baris `design backend:` **sudah ada**, gunakan itu verbatim.
   Engineer tetap berhak override kapan saja; perubahan ditulis lewat
   `/selcy-sync`, bukan diam-diam di sini.
5. **Nilai `pen` (Backend A, pen.dev CLI) tidak valid lagi.** Jika baris
   `design backend:` yang ada menyebut `pen` atau `pen.dev`, itu adalah
   keputusan dari versi skill ini yang masih mendukung backend itu, dan
   **backend tersebut sudah tidak digunakan** — jangan jalankan. Bilangkan
   kepada engineer, perlakukan nilainya sebagai **belum terjawab**, dan
   tanyakan ulang panel ini (Open Design pada OS ini), lalu tulis ulang
   barisnya. Penggantian diam-diam melanggar aturan "baru setelah ditanya",
   dan mengeksekusi nilai yang usang melanggar gerbang stop pada backend
   yang sudah tidak ada.

**Tabel deteksi** (baris pertama yang cocok menang, dari atas ke bawah):

| OS | Open Design MCP | Backend yang diusulkan |
|---|---|---|
| Linux | ada | **C — open-design** (default di server ini) |
| Linux | tidak ada | stop: tidak ada backend. Minta engineer memasang Open Design MCP (daemon) — backend pen.dev sudah tidak digunakan dan bukan alternatif. |
| Windows | ada (VS Code/opencode MCP) | **B — open-design (Windows flow)** |
| Windows | tidak ada | stop: pasang Open Design MCP. |
| macOS | ada | **C — open-design** (daemon Linux-style bila MCP terkoneksi) |
| macOS | tidak ada | stop: belum ada backend teruji. Minta engineer memilih. |

Baris `stop:` di atas adalah gerbang, bukan saran: **saat tidak ada backend
sama sekali, skill ini tidak punya hasil yang bisa dihasilkan**, dan
melanjutkan dengan asumsi ("nanti pasangnya", "coba saja dulu") menghasilkan
mockup yang ditulis tanpa instrument yang seharusnya menulisnya — sebuah
artifak yang terlihat seperti output design tapi tidak melewati quality bar
mana pun. Hentikan, sebutkan backend yang absen, dan biarkan engineer
memasangnya. Jangan tulis `design/NN-*.md` sebagai pengganti:
artifak yang lahir dari run yang tidak pernah menjalankan backend tetap
dibaca downstream oleh `/selcy-implement` dan `/selcy-check` seolah-olah
sah.

**Mode `DECLINED` — engineer menolak pakai backend yang tersedia.** Backend
terpasang dan terdeteksi, tetapi engineer memilih untuk tidak
memakainya pada feature ini (mockup tidak diinginkan, atau sprint tidak
menyediakan waktu design). Itu **keputusan engineer, dan boleh** — tetapi
bukan mode diam. Saat `DECLINED`:

- Tulis tetap `design/NN-<slug>.md`, dengan **judul yang menyatakan
  penolakan**, bukan kosmetik: `DECLINED — design skipped, no frame to
  compare against`. Satu paragraf yang menyebut siapa menolak, kapan, dan
  alasan yang engineer berikan saat itu.
- **Bagian referensi/quality bar kosong**, karena tidak ada artifak yang
  dihasilkan — jangan diisi teks templatik yang menyiratkan gate pernah
  jalan. Field kosong adalah laporan yang jujur; field yang diisi
  dengan bahasa gate adalah klaim palsu bahwa render pernah dibandingkan.
- **Lempar konsekuensinya ke laporan, bukan ke catatan kaki**:
  `/selcy-implement` tetap membangun, dan `/selcy-check` review mode
  **tidak punya frame referensi untuk diverifikasi** — verifikasi render
  (H4) menjadi mustahil pada feature ini, dan itu wajib terlihat di
  laporan review sebagai kelemahan yang dinamai, bukan sebagai celah
  yang dilewati diam-diam.

Lalu nilai backend-nya: `open-design` atau `open-design-windows`.
Nilai `open-design` di Linux/Windows memilih backend C atau B sesuai OS —
lihat kontrak masing-masing di bawah.

| | Backend B — Open Design (Windows) | Backend C — Open Design (Linux daemon) |
|---|---|---|
| Host | Windows / VS Code / opencode, MCP Open Design | Linux, daemon Open Design aktif + MCP terkoneksi |
| Cara kerja | Sama: `start_run` → poll `get_run` → `get_artifact(entry:)`. Agen yang menulis HTML dipilih daemon (`list_agents`); bila `AGENT_AUTH_REQUIRED`, override dengan `agent:` (B-2) | Sama — tool MCP-nya identik, lihat B-2 |
| Daemon HTTP | wajib hidup di port 7456, sering **tidak** otomatis menyala — lihat B-1 | biasanya sudah jalan sebagai service |
| Bentuk karya | sama: satu project OD per proyek SELCy; satu screen = satu artifact dalam project itu | sama |
| Untuk builder | symlink `design/NN-<slug>-ref.html` → artifact di project OD (Step C5) | sama |
| Untuk manusia | `previewUrl` per artifact + PNG yang kamu screenshot sendiri dari previewUrl | sama |
| Pengganti koleksi tunggal | satu project OD berisi semua screen — itulah "file tunggal"-nya | sama |
| `skillId` | `list_skills` bisa mengembalikan `[]` — lanjut tanpa skillId (B-3) | biasaya tersedia; pilih yang bukan `stub: true` |
| PDF | **tertunda** (lihat Backend B) | **tidak ada export PDF**; render PNG via previewUrl/browser |

**Nama artifak yang diterima downstream (`/selcy-implement`,
`/selcy-check`) sama di kedua backend**: `design/NN-*.md` selalu ada,
`-ref.html` selalu ada, PNG/preview selalu ada. Jangan pernah mengubah
penamaan itu — tujuh file lain menganggap kontrak ini tetap.

**Aturan yang dibagi Backend B dan C.** Tools-nya berbeda (B = MCP VS
Code/opencode, C = daemon Linux), tapi kedua backend ini tunduk pada aturan
yang sama, ditulis sekali di sini:

- **`ui-context.md` adalah sumber kebenaran, satu arah.** Token mengalir
  `ui-context.md` → design system Open Design, tidak pernah sebaliknya.
  Kalau `ui-context.md` berubah (lewat `/selcy-sync`), design system-nya
  dibaca ulang: di B maupun C, satu-satunya cara mengubahnya adalah
  `create_project(designSystem: "<slug>")` — lihat Step C1 dan catatan
  di akhir bagian Backend B. Tidak ada tool `set_active_design_system`.
- **`stub: true` dilarang** — di `list_skills` (B maupun C), jangan
  pilih entry yang `stub: true`. `list_skills` mengembalikan daftar
  kosong di beberapa pemasangan — itu bukan error, lihat catatan di
  bagian Backend B.

## Quality bar — the rules this skill must apply

**Inconsistencies must be resolved here, not in the build.** Mockup screens
that disagree with each other are the single biggest source of implementation
drift (field Alamat digambarkan sebagai kotak kosong di tampilan desktop
tetapi input berisi di tampilan mobile — builder ambil keputusan sendiri,
hasilnya menyimpang). Aturan:

- **Satu artifact per breakpoint adalah sumber kebenaran.** State mana yang
  benar dipilih di sini, saat desain dibuat, dan perbedaan antar-tampilan
  disengaja (responsive) atau diperbaiki (error).
- Setiap perbedaan yang disengaja (misalnya chip status berbaris di mobile,
  berekolom di desktop) **ditulis di `design/NN-*.md`** dengan alasannya.
- Jika mockup tidak bisa menunjukkan sebuah state (loading, error, kosong),
  tandai sebagai kosong — builder mengambilnya dari `ui-context.md`.

Desain harus terasa dibuat desainer, bukan digenerate AI. Sebelum membuat
apapun, muat dan terapkan aturan dari skill-skill ini (sudah terpasang di
profile ini):

- **`antislop`** — aturan inti anti AI-slop (10 aturan kualitas). Wajib.
- **`antislop-ui`** — layout/visual halaman web
- **`antislop-layoutmobile`** — layout mobile (saat membuat frame 390px)
- **`antislop-copywriting`** — microcopy, label tombol, teks kosong
- **`ui-ux-pro-max`** — panduan terstruktur: aksesibilitas (kontras 4.5:1),
  touch target (44px+), palet produk, pasangan font, animasi, responsive.
  Query via `scripts/search.py --domain <style|color|chart|ux|typography|gsap> "<query>"`

Dan **cek referensi komponen siap pakai** di
`references/magicui-components/` (64 komponen Magic UI dengan perintah
install resmi di field `installation` tiap file JSON — jangan ditulis
dari memori, dan jangan salin ke perintah package-manager lain: URL-nya
diambil dari file itu sendiri).

## Stuck? Open the inspiration shelf, do not freestyle

Saat bingung pilihan desain (layout, ritme, gerakan, atau gaya visual
secara keseluruhan), buka `references/design-inspiration.md`. File itu
memetakan sumber-sumber ini ke pertanyaan desain konkret:

- **awesome-design-md** — anatomi halaman periodik: blok penyusun landing,
  pricing, dashboard, footer, testimoni. Untuk "halaman tipe X isinya apa
  saja?"
- **magicui** (repo lokal) — efek & komponen visual siap pakai
- **shadcn-ui** (repo lokal) — komponen kerangka standar (dialog, select,
  sidebar, command palette)
- **animata** (repo lokal) — pola layout + animasi scroll (bento grid,
  parallax, reveal)
- **neobrutalism-components** (repo lokal) — fallback gaya visual total saat
  tampilan terlalu aman
- **css-button-generator** (repo lokal) — inventaris tombol
- **motionsites.ai, freefrontend/scroll-trigger-js, designprompts.dev,
  aceternity, designmd-store, getdesign.md** — situs showcase, buka saat
  mencari ide

Lokasi repo lokal: `~/.hermes/profiles/selcy/cache/design-refs/<nama>`
(bawaan; atau `HERMES_DESIGN_REFS` bila profil menyimpannya di tempat lain —
lihat "Dua dependensi yang tidak ada di repo ini" di bagian Portability:
direktori itu diperiksa **sebelum Step 2**, dan tidak adanya dependensi yang
diminta **menghentikan run**, bukan diturunkan diam-diam).
Aturan pakai: **tiru pola, bukan copy hasil** — urutan blok, gerakan, ritme
— dan tetap tunduk quality bar di atas. Setiap referensi yang dipanggil
wajib dicatat di `design/NN-*.md` (sumber + pola yang diambil), agar
tertelusuri dan engineer tahu dari mana suatu keputusan desain berasal.

**Referensi adalah input, bukan pelarian.** Sebelum generate apapun di
Step 2 — bahkan kalau kamu tidak merasa stuck — deklarasikan **minimal
satu pola** dari referensi yang akan dipakai screen ini: nama repo +
blok/pola spesifiknya (mis. "awesome-design-md → pricing: kolom harga
dengan badge populer di tengah", "animata → bento grid 2-kolom untuk
panel antrian"). Pola ini ditulis di `design/NN-*.md` di bagian
**Referensi yang dipakai** bersama alasannya, dan dipakai sebagai
kerangka saat menulis prompt untuk run (backend B dan C sama: agen OD
yang menulis HTML).

Referensi mencegah halaman "dirakit dari memori generik" — sumber utama
AI-slop visual. Layar yang dimulai dari pola yang sudah terbukti punya
ritme dan hierarki yang dirancang manusia; yang dimulai dari kanvas kosong
menyerupai ribuan mockup AI lain. Satu pola minimum ini adalah pintu
masuknya; sisanya tetap mengikuti quality bar di atas.

## Identitas visual — sekali per proyek, di kickoff

Quality bar di atas menjaga **bagaimana** sebuah layar dibangun (kontras,
touch target, bukan AI-slop). Pertanyaan yang lebih awal dan sekali per
proyek: **kenapa produk ini terlihat seperti produk ini, dan bukan seperti
ribuan mockup templatik**. Kedua pertanyaan berbeda — yang pertama
diperiksa per-frame, yang kedua hanya bisa dijawab sebelum frame pertama
digambar. Jawabannya menjadi bagian dari `design/00-kickoff.md`, bukan
note per-fitur.

Tiga keputusan, semuanya pada saat kickoff (Step 1 / F1), dijawab sebelum
token pertama:

1. **Ambil dari bidangnya, bukan dari palet generik.** Warna, tipografi,
   dan ritme layar diturunkan dari industri, material, dan bahasa visual
   bidang produk itu. Audit tool terasa seperti dashboard keuangan, bukan
   landing page konsumer; katalog museum tidak memakai chrome SaaS.
   Kalau `## Design Reference` atau engineer tidak memberi arahan, ajukan
   pertanyaannya — jangan memilih palet dari memori.
2. **Kenali pola cluster AI, sebagai kalibrasi.** Desain yang di-generate
   hari ini berkumpul di sekitar beberapa wajah: latar cream hangat dengan
   serif display dan aksen terakota; near-black dengan satu aksen
   acid-green/vermilion; broadsheet hairlines dan zero border-radius;
   "SaaS-card kit" — konten dipotong jadi kartu rounded identik, satu
   border-radius untuk semuanya; dan template chrome — eyebrow label
   ALL-CAPS tracked-out di atas setiap heading. Ini **tanda kalibrasi,
   bukan larangan** — tahu kapan kamu berdiri di salah satunya, dan pilih
   dari alasan, bukan dari kebiasaan.
3. **Habiskan keberanian di satu tempat.** Satu gestur berani per
   produk — tipografi display yang besar, atau satu warna jenuh, atau
   satu pola grid yang tidak biasa — bukan semuanya sekaligus. Produk
   yang berani di mana-mana tidak berani di mana pun. Pertanyaannya:
   kalau satu elemen dihapus, apa yang membuat produk ini dikenang?

**Mekanisme, bukan selera.** Setiap keputusan identitas ditulis sebagai
nilai konkret: 4–6 hex bernama (bukan "biru tua"), 1–2 keluarga font
dengan peran masing-masing, satu konsep layout dalam satu kalimat.
Nilai-nilai ini mengalir ke `ui-context.md` sebagai token (lewat
`/selcy-sync` bila kickoff menyimpannya), sehingga setiap layar
berikutnya memakainya tanpa kembali bertanya. Kualitas dasar — responsif
sampai mobile, focus visible, reduced motion, palet harmonis — berlaku
tanpa diumumkan; itu lantai, bukan ciri.

## Backend C — Open Design di Linux (daemon + MCP)

Backend untuk host Linux tempat daemon Open Design berjalan dan MCP-nya
terkoneksi dari sesi Hermes/opencode ini. Semua interaksi lewat tool MCP
`mcp__open_design__*`. Jebakannya (`od export` image, route `full_plan`
dari klien eksternal, polling, biaya, nama tool MCP, `.od-frames/`) ada
di `references/open-design-known-gotchas.md` — baca saat backend C
dipilih, tidak semua sekaligus.

**Penting: agen OD yang men-generate, bukan kamu.** Backend B dan C
sama: Open Design menugaskan agen internalnya (CLI yang dipilih
daemon dari `app-config.json` `agentId` — **pilihan itu bisa berubah
antar host dan bisa gagal autentikasi; lihat B-2**) untuk menulis
kode HTML. Tugasmu adalah menulis prompt yang presisi lalu poll sampai
selesai — **jangan tulis HTML sendiri menggantikan agen OD**
(`write_file`/`create_artifact` hanya untuk artifact yang sudah ada,
bukan menulis desain baru), karena kualitas desain datang dari
pipelinenya. Kalaupun hasilnya kurang, iterate lewat prompt baru, bukan
dengan menimpa file manual.

**Kamu adalah operator MCP, bukan desainer HTML.** Lihat Step C4 untuk
alur lengkapnya, dan "Backend C vs B" di akhir bagian ini untuk
hal-hal yang berbeda antara B dan C.

### Step C0: Pastikan koneksi dan akun

- `mcp__open_design__list_projects` — harus merespons. Kalau gagal,
  stop: tidak ada backend. Jangan coba pen.dev — backend itu sudah tidak digunakan.
- `get_vela_login_status` — `loggedIn: true` wajib (login daemon, bukan
  biaya). **Catat `account.plan` dan `account.balanceUsd`** — ada untuk
  kelengkapan, **tapi umumnya tidak relevan untuk backend C di host
  self-hosted**: daemon memakai `agentId` dan model dari
  `app-config.json` (`agentModels.<agentId>.model`), dan biaya mengalir
  lewat endpoint yang sudah kamu konfigurasi sendiri (lihat di bawah).
  Sampaikan kalau nilainya mencurigakan (mis. plan cloud aktif padahal
  yang dipakai model local), bukan sebagai peringatan biaya default.
- **Cek dari mana biaya benar-benar mengalir** sebelum run pertama:
  1. `mcp__open_design__list_agents` — daftar agent terpasang + model
     default-nya. Yang dipakai adalah `agentId` dari `app-config.json`.
  2. Konfigurasi model: `agentModels.<agentId>.model` di
     `<OD data dir>/app-config.json`. Nilai custom (mis.
     `custom:omniroute:...`) berarti endpoint **milikmu sendiri** —
     open source atau provider local, gratis menurut aturan endpoint
     itu, sama seperti Hermes. Kalau nilainya model Cloud berbayar
     (mis. claude-opus), **barulah** ada biaya OD per run.
  3. Event log run: `grep 'API call #' <eventsLogPath>` menampilkan
     `model=… provider=… cache=…` per call. `provider=custom` +
     `cache=100%` = arus ke endpointmu, pada dasarnya $0.
- **Kesalahpahaman umum** (diharapkan ditiadakan): `plan: free` /
  `balance: $0` di `get_vela_login_status` **bukan** sinyal "OD akan
  gagal di run besar". Akun daemon login itu untuk autentikasi daemon,
  bukan billing inferensi. Inferensi mengikuti model yang dikonfigurasi
  daemon — `agentModels.<agentId>.model` di `app-config.json`, yang
  nilainya `default` berarti model dari CLI itu sendiri (milik engineer),
  bukan billing Open Design. OD self-hosted memang **bisa** pakai
  model open-source atau dari endpoint sendiri, tidak seperti pen.dev
  yang model-nya diatur vendor.
- Catat outputnya di `design/00-kickoff.md`.

### Step C1: Buat project (sekali per proyek SELCy)

**Satu proyek SELCy = satu project OD.** Ini pengganti "satu karya tunggal
utuh" — jangan pernah membuat project OD per screen.

```text
create_project(name: "<project-slug>" [, skill: "<skillId>"])
  → projectId  (contoh: "my-dashboard-a1b2c3")
```

- `name` = slug proyek, stabil, dari `project-overview.md`.
- **Catat `projectId` di `ui-context.md` (baris `open-design project
  id:`) dan di `design/00-kickoff.md`.** Ini wajib: semua run
  berikutnya membaca projectId itu, dan ID di-generate daemon (tidak
  bisa ditebak).
- `skill` opsional di sini; bisa juga dikirim per-run di `start_run`.

### Step C2: Pilih skillId untuk screen ini

Daftar lengkap lewat `list_skills`. Penamaan **bukan**
`od:prototype:...` — id skill bermacam-macam. Pilihan
umum (verifikasi id di host-mu karena bisa berubah):

| Kebutuhan screen | skillId kandidat |
|---|---|
| Dashboard, app screen, UI aplikasi umum | `frontend-design`, `web-artifacts-builder`, `artifacts-builder` |
| Landing page / halaman publik | `frontend-design`, `frontend-dev` |
| Editorial / minimalis | `minimalist-ui` |
| Login/auth flow (mobile) | `login-flow` |
| Data-viz berat | `d3-visualization`, `data-report` |
| Clone tampilan eksisting | `web-clone` |

Setiap skill punya flag `designSystemRequired`. **Diverifikasi pada
daemon Linux (A/B run, Des 2026): flag `true` tidak menahan run.**
`start_run(skill: "frontend-design")` — skill dengan
`designSystemRequired: true` — pada project `designSystemId: null`
berhasil: `status: "succeeded"`, artifact lahir, token eksplisit di
prompt diikuti 100%. Jadi flag itu **syarat lembut, bukan gate**:
prompt eksplisit token tetap cara utama (lihat Step C3).

### Step C3: Design system bridge (sekali per proyek)

`ui-context.md` tetap sumber kebenaran. **Tool design system-nya
belum stabil antar versi daemon — jangan menganggap langkah ini
otomatis.** Berikut ini diverifikasi terhadap daemon 0.27.3 di host
Windows; di daemon versi lain mungkin berbeda, jadi uji sekali per
pemasangan sebelum janji kepada engineer:

- **Daftar katalog: `list_plugins`** (bukan `list_resources` — tool
  itu tidak ada). `list_plugins` mengembalikan ratusan plugin, 
  143 di antaranya ber-tag `design-system-*` (contoh:
  `design-system-claude`, `design-system-airbnb`,
  `design-system-minimal`, `design-system-neobrutalism` …). Setiap
  entri membawa `id`, `title`, `description` (ringkasan visualnya),
  `kind`, `tags`.
- **Membaca detail satu design system: belum ada tool MCP-nya.**
  `read_resource` / URI `od://design-systems/<slug>/DESIGN.md` yang
  ditulis versi skill sebelumnya **bukan tool MCP yang ada** (daemon
  ini hanya punya 22 tool — lihat B-3). Yang tersedia adalah
  `description` plugin itu sendiri; baca itu sebagai ringkasan
  visual, dan bilangkan kepada engineer kalau detail hex/typography
  tidak bisa dibaca lewat MCP dari sini.
- **Memasang: `create_project(designSystem: "<slug>")`.** **Peringatan
  diverifikasi:** bug ini terjadi pada daemon 0.27.3 — setiap slug
  (`default`, `design-system-claude`, dll.) ditolak dengan
  `DESIGN_SYSTEM_NOT_FOUND`, meski slug itu muncul di `list_plugins`.
  Jadi **jangan mengandalkan parameter ini sampai terverifikasi di
  pemasangan engineer**; `create_project` tanpa `designSystem`
  berhasil (project `designSystemId: null`), lalu setiap token
  disebut eksplisit di setiap prompt `start_run`.

**Token eksplisit di prompt adalah cara utama dan terverifikasi.**
Karena `ui-context.md` adalah sumber kebenaran dan memasang slug
mayor menimpanya (token `ui-context.md` tidak dipakai agen), **kirim
token (warna hex, font, radius) eksplisit di setiap prompt
`start_run`**. Itu memakai token milik proyek SELCy sendiri, bukan
token katalog siap pakai. Nyatakan ke engineer: pakai token sendiri
(default, terverifikasi) atau pakai slug katalog (kalau `designSystem`
bisa dipasang di pemasangan engineer — uji dulu, dan kalau slug
terpasang, token `ui-context.md` ditimpa).

Aturan: **pemilihan adalah keputusan engineer** — kandidat
(dengan `description` plugin sebagai ringkasan) wajib disampaikan di
kickoff, bukan dipilih diam-diam. Aturan satu arah dan follow-up
`selcy-sync` ada di blok "Aturan yang dibagi B dan C" di atas.

### Step C4: Tiap screen = satu run

Loop per screen dari `## Design Reference`:

1. `start_run(project: "<projectId>", skill: "<skillId>", prompt: “…”)`.
   **`prompt` wajib memuat**: screen apa, lebar (1360/390/820), isi
   per blok, token warna/font/radius dari `ui-context.md` atau rujukan
   ke design system slug, dan `screenRole`. Sertakan eksplisit:
   “screen ini milik fitur NN proyek <produk>—pertahankan konsistensi
   dgn screen lain dalam project OD ini.”

   **Aturan anti-slop wajib di prompt, verbatim — bukan “ikuti quality
   bar” yang abstrak.** Di backend ini agen OD yang menulis HTML, jadi
   10 aturan antislop hanya sampai ke output kalau dikatakan kepadanya.
   Sebutkan minimal: tidak ada `alert()`/`prompt()`/`confirm()`, tidak
   ada emoji sebagai ikon, tidak memakai palet indigo/violet default
   kecuali token `ui-context.md` menetapkannya, tidak ada teks
   placeholder (Lorem ipsum, John Doe), microcopy memakai kata kerja
   produk bukan “Click here”. Setelah run selesai, grep artifact-nya:
   pelanggaran yang lolos ditegakkan lewat `start_run` baru yang
   menunjuk tepat pelanggarannya (“hilangkan `alert()` di tombol
   submit, ganti toast”), bukan lewat edit manual — lihat langkah 5
   (post-run anti-slop gate) di Step 2.
2. `start_run` langsung mengembalikan `runId` — **jangan memblokir turn kamu sambil menunggu di dalamnya**. Hint resmi: run butuh 5–30 menit.
3. Poll `get_run(runId)` setiap 30–60 detik. `status: "running"` +
   mtime file statis = agen sedang berpikir, **bukan hang** — jangan
   `cancel_run` karena tidak sabar, dan **jangan substitusi
   `write_file`/`create_artifact` untuk menulis desain sendiri**.
   Laporkan “still working” ke engineer sambil menunggu.
4. Terminal: `status: "succeeded"` + `artifactPaths` + `deliverableValid`
   + `previewUrl`. `agentMessage` berisi ringkasan agen OD — baca dan
   sampaikan ke engineer. Kalau `failed`, lihat `failureCategory` /
   `failureAction`; coba ulang dgn prompt yang diperbaiki (paling banyak
   2 ronde), lalu laporkan jika masih gagal.
   **Kasus khusus `strategyTask.route: "full_plan"`** — diverifikasi
   pada daemon Linux (source install, od-next-strategy v3.3.8):
   `route: "full_plan"` adalah **label kebijakan plugin strategi,
   bukan janji 2-run.** Run biasa yang langsung menghasilkan artifact
   dalam satu run membawa `route: "full_plan"` dengan
   `inputStage: "request"`, `display.runIds` berisi **satu** run,
   `settlementReason: "ended"`, `executionIntent: "produce"`, dan
   `deliverableValid: true`. **Jangan menganggap `route:
   "full_plan"` berarti ada run kedua yang harus ditunggu.**

   Kapan 2-run benar-benar terjadi: `display.runIds` memiliki **dua**
   entri dan `display.currentRunId` berpindah ke runId baru
   (`inputStage: "production"`). Run pertama biasanya `artifactCount:
   0` + `deliverableValidation: "no_artifact"` — itu **bukan
   kegagalan**. Lanjutkan poll ke runId baru itu sampai terminal.
   Jangan memulai `start_run` baru — akan menggandakan pekerjaan dan
   merusak rantai percakapan. Tanda yang **salah**: `route:
   "full_plan"` sebatas sendiri; yang benar adalah **pasangan**
   `display.runIds` panjangnya > 1 dan `artifactCount: 0` di run
   pertama.
   **Kasus khusus project multi-screen**: `status: "succeeded"` +
   `artifactPaths` berisi file, tapi `deliverableValid: false` dan
   `deliverableValidation: "entry_missing"` — itu **bukan kegagalan
   run**. Daemon tidak memelihara satu `entryFile` project untuk
   artifact yang ditulis agen (`get_project` mengembalikan
   `entryFile: null` pada project multi-artifact yang sehat —
   konstan, bukan error). Yang terjadi: run ini menulis screen
   **kedua** ke project yang sudah punya artifact lain, sehingga
   tidak ada satu entry tunggal. **Yang menentukan sukses adalah
   `status: "succeeded"` + `artifactPaths` berisi file yang
   diminta + file itu ada di `resolvedDir`** — bukan
   `deliverableValid`. Ambil entry file dari `artifactPaths` run
   ini (lihat B-3 untuk konsekuensi `get_artifact`).
5. Mobile 390px adalah **run terpisah** dalam project yang sama, dengan
   prompt eksplisit "versi mobile, 390px, dari screen <nama>".

Satu hal yang tidak ada di backend B: **OD menulis artifact ke path
generate-nya sendiri** (`artifactPaths`) di dalam project OD, **bukan ke
`design/` proyek SELCy**. Kontrak `design/` dijaga lewat symlink —
lihat Step C5.

### Step C5: Symlink ke `design/` (wajib setiap run)

`/selcy-implement` dan `/selcy-check` membaca `design/` — kontrak yang
tidak boleh berubah. Setelah run sukses:

```bash
# 1. Resolve lokasi fisik artifact. JANGAN asumsi path tetap — dapatkan
#    dari MCP, lalu konversi ke relatif dengan python/os.path. Menghitung
#    ../../ manual adalah sumber bug paling umum di langkah ini.
python3 - "$PROJECT_DIR" "$ARTIFACT_PATH" "$PROJECT_ID" "$OD_DATA_DIR" <<'PY'
import os, sys
project_dir, artifact, project_id, od_data_dir = sys.argv[1:5]

# artifactPaths dari get_run adalah path RELATIF terhadap direktori
# project OD, bukan terhadap OD_DATA_DIR. os.path.join(od_data_dir,
# artifact) menghasilkan path yang tidak ada — bug nyata di versi
# skill sebelumnya, ditemukan dari run uji di host Windows.
resolved = None
for base in (os.path.join(od_data_dir, "projects", project_id), od_data_dir):
    cand = os.path.join(base, artifact)
    if os.path.exists(cand):
        resolved = cand
        break
if resolved is None:
    sys.exit(f"artifact tidak ditemukan: {artifact} (dari get_run) tidak ada "
             f"di {od_data_dir}/projects/{project_id} maupun {od_data_dir}. "
             f"Jangan meneruskan symlink ke path yang tidak ada — periksa "
             f"kembali projectId dan artifactPaths dari get_run.")

link = os.path.join(project_dir, 'design', 'NN-<slug>-ref.html')
os.makedirs(os.path.dirname(link), exist_ok=True)
if os.path.islink(link) or os.path.exists(link):
    os.remove(link)
target = None
try:
    target = os.path.relpath(resolved, os.path.dirname(link))
except ValueError:
    # Windows lintas drive (C: vs D:) — relpath tidak mungkin.
    # Ini pengecualian yang didokumentasikan di aturan di bawah:
    # fallback absolute path, wajib dicatat di design/NN-*.md.
    target = resolved
os.symlink(target, link)
kind = 'relative' if target != resolved else 'ABSOLUTE (fallback lintas drive)'
print(link, '->', os.readlink(link), ' [%s]' % kind)
if kind.startswith('ABSOLUTE'):
    print('WARNING: symlink absolute lintas drive — catat pengecualian ini')
    print('di design/NN-<slug>.md (lihat aturan "Absolute path dibolehkan')
    print('sebagai fallback" di bawah).')
PY
```

**`ARTIFACT_PATH` itu `get_run.artifactPaths`** — array string.
Stringnya adalah **nama file relatif terhadap direktori project OD**
(contoh: `"probe.html"`, `"exports/screen-03.html"`), **bukan** path
mutlak dan **bukan** relatif terhadap `OD_DATA_DIR`. Langkah resolve
di atas mencoba `OD_DATA_DIR/projects/<projectId>/<artifact>` dulu
(bentuk yang diverifikasi), kemudian `OD_DATA_DIR/<artifact>` (bentuk
beberapa versi daemon) — dan **keluar dengan error** kalau keduanya
gagal, karena symlink ke file yang tidak ada adalah bug yang
didiamkan.

**Cara menemukan `OD_DATA_DIR`** (urutan, berhenti di yang pertama
berhasil):

1. `get_project(project: "<projectId>")` → **`resolvedDir`** (paling
   andal; jalankan ini dulu setiap run). Path yang dikembalikan adalah
   `<OD_DATA_DIR>/projects/<projectId>` — naik **dua** tingkat
   (`dirname` dua kali) untuk dapatkan `OD_DATA_DIR`-nya. Naik satu
   tingkat hanya memberi `<OD_DATA_DIR>/projects`, bukan data dir.
2. Fallback — cari direktori project secara fisik:
   `find /root/open-design/.od "$HOME/open-design/.od" -maxdepth 3 -type d -name "<projectId>"`.
   Path bervariasi per host dan versi daemon; gunakan hanya hasil yang
   persis cocok dengan `projectId` dari `get_run`.

Aturan:

- **Relative, bukan absolute** — link absolute tidak portabel antar mesin
  engineer. `os.path.relpath` yang menghitungnya, **bukan kamu**; contoh
  `../../open-design/.od/projects/…` di skill ini hanya ilustrasi, dan
  jumlah `../` tidak boleh ditulis tangan. Kalau project SELCy dan data
  OD berada di filesystem berbeda (relpath tidak mungkin), lihat
  pengecualian di bawah.
- Path fisik bisa berubah antar versi daemon — **selalu resolve dari
  `get_run.artifactPaths` + `get_project.resolvedDir`**, lalu
  konversi ke relative. Jangan hardcode `probe/…` atau `exports/…`.
- `artifactRef` (`projectId` + `entryFile`) adalah identitas stabil —
  simpan di `design/NN-*.md`. `previewUrl`/`studioUrl` **tidak stabil**
  (berubah saat daemon restart) — simpan sebagai info tambahan saja.
- `design/NN-<slug>.md` selalu file asli, bukan symlink.
- **Absolute path dibolehkan sebagai fallback** kalau project SELCy
  dan data OD beda filesystem (symlink relative tidak bisa menembus filesystem boundary) —
  tetapi wajib dicatat di `design/NN-*.md` sebagai pengecualian.

### Backend C vs B — ringkasan anti-bingung

Tool MCP-nya **sama** untuk B dan C (lihat B-3 untuk daftarnya).
Perbedaannya hanya host, dan tiga hal itu sudah ditulis di bagian
Backend B: daemon HTTP yang harus dinyalakan manual di Windows (B-1),
`agentId` dipilih daemon dari CLI yang terdeteksi (B-2), dan
`list_skills` yang bisa mengembalikan daftar kosong (B-3). Karena
toolnya sama, **Step C0–C5 berlaku untuk kedua backend**.

- **Tidak ada `collectionId`.** Padanannya = `projectId`. Jangan
  mencari tool `register_open_design_artifact` / `prepare_open_design_brief`
  / `check_open_design_artifact` / `export_open_design_artifact` /
  `create_open_design_design_system` — tool itu **tidak ada di MCP
  Open Design yang sebenarnya** (nama asli: `create_artifact`,
  `collect_brief`, `start_run`, `get_run`, `get_artifact`).
- **Tidak ada anda menulis HTML.** Agen OD yang menulis. Lihat Step C4.
- **Run adalah satuan kerja**: satu screen per run. Jangan merge banyak
  screen ke satu run agar "cepat" — konsistensi antar-screen
  lain jadi tidak terjaga.
- **Do not open PNG** berlaku di sini: previewUrl OD
  cukup, jangan load multi-megabyte PNG ke vision context (sama
  crashnya).

## Backend B — Open Design (Windows, VS Code, opencode)

Backend untuk host tanpa daemon Linux. Semua interaksi lewat tool MCP
Open Design yang terdaftar di sesi ini (VS Code, opencode, atau client
MCP lain — 22 tool, daftarnya lewat `list_projects` yang merespons).
**Backend B dan C memakai tool MCP yang sama** — perbedaannya hanya
bentuk host: C adalah daemon Linux yang dipasang sendiri, B adalah
pemasangan desktop/Windows. Karena toolnya sama, urutan kerjanya pun
sama: **Step C0–C5 berlaku untuk B dan C**, diganti satu per satu sudah
tertuju.

Bagian ini hanya menulis tiga perbedaan B yang nyata, dan satu
kerancuan yang harus diluruskan.

### B-1: MCP server-nya adalah proxy — daemon HTTP harus hidup

`od mcp` (subcommand `mcp` dari `daemon-cli.mjs`) **bukan server
standalone**: ia proxy ke daemon HTTP Open Design di port 7456
(env `OD_DAEMON_URL`). Aplikasi desktop Open Design yang berjalan
**tidak otomatis menyalakan daemon itu** —prepare Open Design sedang
dibuka, port 7456 tetap tidak mendengarkan, dan tool MCP apa pun akan
**hang tanpa error** (bukan gagal dengan pesan, hanya tidak pernah
kembali). Kondisi ini sulit didiagnosis karena kelihatannya
" MCP terpasang tapi toolnya tidak ada".

**Cek sebelum gunakan (sekali per sesi, pertama kali skill ini dipakai
di sesi berjalan):**

1. `mcp__open_design__list_projects` — harus merespons dalam hitungan
   detik. Merespons → daemon hidup, lanjut.
2. **Timeout / tidak kembali** → daemon tidak hidup. Jangan
   menyalakan daemon dari dalam skill ini tanpa bilang engineer —
   tulis satu baris perintah yang engineer jalankan sendiri:

   ```bash
   # Git Bash / terminal sama yang dipakai menyalakan daemon Linux
   "C:\Users\<user>\AppData\Roaming\Open Design\en\<id>\Open Design.exe" \
     "C:\Users\<user>\AppData\Roaming\Open Design\launcher\channels\stable\
namespaces\release-stable-win\versions\<versi>\payload\resources\app\
prebundled\daemon\daemon-cli.mjs" --no-open
   ```

   Path panjang itu versi-spesifik — **jangan hardcode**; dapatkan dari
   `claude mcp list` atau dari konfig MCP client yang engineer pakai
   (entry `open-design` mencantumkan path `daemon-cli.mjs`). Log sukses:
   `[od] listening on http://127.0.0.1:7456`.
3. Setelah daemon hidup, ulangi `list_projects`. Kalau masih timeout,
   stop: ini bukan kondisi yang bisa diperbaiki dari skill ini, dan
   skill ini tidak punya hasil tanpa MCP yang merespons.

**Catatan untuk daemon Linux (Backend C):** daemon di host Linux
biasanya sudah berjalan sebagai service / dijalankan engineer sekali
sebelum sesi (itulah sebabnya Step C0 hanya memanggil MCP-nya, bukan
menyalakan daemon). Perbedaan ini hanya di **siapa menyalakan daemon
pertama kali**, bukan di toolnya.

### B-2: `agentId` — default daemon, fallback wajib kalau auth gagal

`list_agents` di host Windows mengembalikan CLI yang terdeteksi di
`PATH` (`claude`, `opencode`, `copilot`, `byok-*`) — **bukan**
`hermes`. Itu nama CLI yang terinstall di mesin engineer, bukan
agent internal Open Design. `app-config.json` di data dir
memilih agent mana yang menjalankan `start_run`.

**Default: jangan kirim `agent` ke `start_run`.** Pilihan daemon
adalah keputusan engineer tentang CLI mana yang dipakainya.
**Tapi ada satu pengecualian yang terverifikasi secara empiris
(daemon 0.27.3, host Windows — lihat `references/open-design-known-gotchas.md`):**

Bila `get_run` mengembalikan:

```
status: "failed"
errorCode: "AGENT_AUTH_REQUIRED"
failureCategory: "auth"
failureAction: "login"
retryable: false
agentId: "claude"
```

…agent pilihan daemon (di sini `claude`) **tidak ter-autentikasi**
terhadap endpoint Anthropic custom yang dipakai CLI itu — pesan
inner agent: "Not logged in · Please run /login". Run langsung
gagal; `retryable: false` berarti prompt yang diperbaiki tidak
akan menolong. **Satu-satunya pemulihan yang terverifikasi:
kirim `agent: "opencode"` (atau agent lain dari `list_agents`
yang autentikasinya sehat) ke `start_run`.** Daemon menerima
parameter itu dan meng override pilihan `app-config.json`.

Urutan yang benar:

1. `start_run` **tanpa** `agent` (hormati default daemon).
2. Kalau `get_run` → `AGENT_AUTH_REQUIRED`: `start_run` ulang
   dengan `agent: "<entry dari list_agents yang bukan agent yang
   gagal>"`, `requestId` baru, prompt yang sama.
3. Kalau masih gagal dengan agent kedua: laporkan ke engineer —
   ini masalah autentikasi CLI di mesinnya, bukan masalah prompt.
   **Jangan loop ke agent ketiga.**

**Izin model biaya:** `app-config.json`
`agentModels.<agentId>.model` — nilai `default` berarti ikut
konfigurasi CLI itu sendiri (yang berarti model yang engineer
sudah punya / langganannya sendiri, bukan billing Open Design).
Lihat Step C0 untuk aturan membaca ini.

### B-3: 22 tool yang ada — dan tool yang tidak ada

Daftar tool MCP Open Design yang sebenarnya (diverifikasi terhadap
pemasangan Windows dan daemon Linux):

`list_projects`, `get_project`, `create_project`, `delete_project`,
`list_files`, `get_file`, `get_artifact`, `create_artifact`,
`write_file`, `delete_file`, `search_files`, `get_active_context`,
`list_skills`, `list_plugins`, `list_agents`, `collect_brief`,
`confirm_brief`, `start_run`, `get_run`, `cancel_run`,
`get_vela_login_status`, `start_vela_login`.

**`get_artifact` butuh `entry:` eksplisit.** Daemon tidak
memelihara `metadata.entryFile` untuk artifact yang ditulis agen
(diverifikasi: `get_project` mengembalikan `entryFile: null` pada
project multi-artifact yang sehat — ini konstan, bukan kondisi
error). Memanggil `get_artifact(project: "<projectId>")` tanpa
`entry:` gagal: *"no entry file: pass entry=\"...\" or set the
project's metadata.entryFile"*. Bentuk yang benar:

```
get_artifact(project: "<projectId>", entry: "<entryFile>")
```

`<entryFile>` diambil dari `get_run.artifactPaths[0]` run yang
baru saja selesai — itu path relatif terhadap direktori project,
sekaligus nama file entry-nya. **Jangan ambil dari `get_project`
(mungkin `null`); selalu dari `get_run`.**

**Tool yang dirujuk versi lama skill ini dan TIDAK ADA:**
`register_open_design_artifact`, `prepare_open_design_brief`,
`check_open_design_artifact`, `export_open_design_artifact`,
`create_open_design_design_system`, `set_active_design_system`,
`list_open_design_skills`. Itu nama MCP legacy Open Design —
versi skill sebelumnya menulis urutan kerja Backend B seakan-akan
tool itu ada. **Mengikuti urutan itu di MCP yang sekarang adalah
kesalahan yang tidak akan tebakan: setiap langkah gagal sebagai
"tool not found", dan tidak ada `collectionId` untuk
menggantinya.** Padanannya `projectId` (lihat Step C1).

**`list_skills` mengembalikan `skills: []` di beberapa pemasangan**
(termasuk host Windows ini) — bukan error, bukan berarti skill
tidak mendukung apa pun. Lanjutkan tanpa `skillId`
(`start_run` tanpa `skill` memakai default daemon).

### B-4: `design system` — tidak ada tool terpisah

`create_project(designSystem: "<slug>")` satu-satunya cara untuk
mengikat project ke design system. **Tidak ada
`create_open_design_design_system` dan tidak ada
`set_active_design_system`** — design system dipilih saat project
dibuat, dan kalau `ui-context.md` berubah, perubahan itu
ditangani dengan project baru atau ditanggung sebagaimana adanya
(catat di `design/00-kickoff.md` bahwa design system project
lebih tua dari token sekarang — sebuah **keterbukaan, bukan
ganti diam-diam**). Ikat sekali per proyek SELCy, samen dengan
Step C1.

## Output: `design/NN-<nama>.md`

Backend-neutral. Isi minimum setiap run:

- **Frame index**: frame id + nama + breakpoint yang dibuat run ini
  (`artifactCount` + `artifactPaths` + `deliverableEntryFile` dari `get_run`)
- **Token yang dipakai**: warna (hex), font, radius — disalin dari
  `ui-context.md` atau diumumkan kalau baru (lalu `ui-context.md`
  diperbarui lewat `/selcy-sync`, bukan di sini diam-diam)
- **Keputusan inkonsistensi**: perbedaan antar-frame yang disengaja +
  alasan (misalnya "chip status kolom di desktop, baris di mobile —
  mengikuti frame M02")
- **Komponen siap pakai**: nama komponen magicui/shadcn yang dipakai + perintah install
- **Referensi yang dipakai**: minimal satu pola dari referensi (nama repo + blok/pola + alasan) — lihat "Referensi adalah input, bukan pelarian"
- **State yang tidak digambarkan**: loading/error/empty — dari mana
  (ui-context.md default)
- **Lokasi artifak** (backend B dan C sama): `projectId` +
  `artifactPaths` + `deliverableEntryFile` + `previewUrl` (dari
  `get_run`), `artifactRef` (projectId + entryFile), symlink
  `design/NN-<slug>-ref.html` → file fisik di project OD. PNG per
  screen bukan output MCP — lihat "Screenshot artifak" untuk cara
  membuatnya dari `previewUrl`.

File ini adalah apa yang `/selcy-implement` baca sebagai kontrak visual,
bersama `-ref.html`.

## Commands

Satu perintah, mode diambil dari argumen:

- **No argument** → mode per-fitur (default). Desain satu fitur, satu
  obrolan, lalu `/selcy-implement NN` di obrolan baru.
- **`full`** → mode batch. Desain setiap fitur UI dalam satu obrolan,
  berurutan, lalu satu tinjauan gabungan dari seluruh surface. Mode ini
  menggantikan `/selcy-design full` (lihat **Mode full** di bawah).

## Mode full

`/selcy-design full` — pintu batch untuk produk yang data model-nya
sudah stabil. Jalankan **sekali per proyek**, setelah `/selcy-sdd` (atau
`/selcy-audit`) menulis bundle dan **sebelum `/selcy-implement`
pertama**. Menggantikan panggung desain dari loop, bukan menambahinya —
menjalankan mode ini lalu juga menjalankan mode per-fitur adalah
menggandakan kerja.

**Pertukarannya, dinyatakan di depan.** Setiap layar didesain sebelum
umpan balik build ada. Mode per-fitur mendesain fitur 05 **setelah**
fitur 03 dibangun, jadi mockup untuk 05 merefleksikan data model yang
sebenarnya dihasilkan 03. Mode full mendesain 03 dan 05 di waktu yang
sama, jadi mockup 05 merefleksikan apa yang **dikatakan** spec tentang
03. Kalau keduanya berbeda, beberapa layar menjadi usang dan digambar
ulang.

Itu harganya. Apa yang dibeli: satu tinjauan yang mencakup seluruh
permukaan produk, token konsisten di setiap layar secara konstruksi, dan
tidak ada pergantian konteks desain-vs-build per fitur. Engineer
menyetujui satu hal, bukan tujuh.

**Panel pertukaran adalah pertanyaan pertama, wajib, bukan opsional.**
Jangan mulai mendesain dengan asumsi diam-diam — sebuah run yang
mendesain 8 layar yang engineer ingin didesain per-fitur adalah run yang
harus dibuang.

### Step F0: Gate

1. `context/feature-specs/` ada dan berisi specs? Tidak → stop, bundle
   belum siap. Sebut `/selcy-sdd`.
2. `context/ui-context.md` mencatat baris `design backend:`? Tidak →
   stop. Sebut `/selcy-design` (yang punya deteksi) dan katakan engineer
   juga bisa menjawab pertanyaan backend di sana lalu kembali.
   Ya → pakai backend itu verbatim untuk setiap layar.
3. Pindai setiap spec untuk `## Design Reference`. **Tidak ada spec yang
   membawanya** → stop dan katakan: produk ini tidak butuh mockup, mode
   ini tidak ada kerjaan. Itu bukan kegagalan.
4. Spec yang membawanya: **N**. Daftarkan ke engineer dengan nomor dan
   namanya, nyatakan pertukaran di atas, dan ajukan satu pertanyaan:
   batch semua N sekarang (mode ini), atau desain per fitur di dalam
   loop (`/selcy-design NN`)? Defaultnya per fitur. Hanya setelah
   engineer memilih batch, run berlanjut.

### Step F1: Kickoff

Sama seperti Step 1 mode per-fitur (sekali per proyek): jawab **tiga
keputusan identitas visual** dulu (lihat "Identitas visual"), baca
`ui-context.md`, buat karya produk di backend tercatat dengan
shell navigasi, ekspor PNG/previewUrl kickoff, tunggu persetujuan
engineer **sebelum** fitur pertama dibangun. Design system adalah
kontrak; mengubahnya setelah 10 layar ada adalah pekerjaan besar.

### Step F2: Desain setiap fitur, berurutan, dalam obrolan ini

Untuk setiap spec yang membawa `## Design Reference`, **urutan fitur**:

1. Baca `## Design Reference` spec itu + `ui-context.md` + layar yang
   sudah didesain di run ini (konsistensi antar-fitur lebih penting di
   sini daripada di mode per-fitur, karena tidak akan ada umpan balik
   build di antaranya).
2. Terapkan quality bar — `antislop`, `antislop-ui`,
   `antislop-layoutmobile`, `antislop-copywriting`, `ui-ux-pro-max`,
   dan referensi komponen siap pakai. Standar yang sama dengan mode
   per-fitur.
3. Desain layar fitur di backend tercatat, mengikuti **Step 2 mode
   per-fitur** untuk backend itu (A/B/C sesuai `design backend:`).
4. **Stop pada kegagalan pertama.** Error backend, gate mismatch,
   inkonsistensi yang tidak bisa diselesaikan — run berhenti di situ dan
   melaporkan fitur mana yang menghentikannya. Jangan lanjut ke fitur
   berikutnya dengan harapan lebih baik; kegagalan di tengah batch
   adalah kegagalan batch. Engineer menyelesaikannya dan re-run dari
   fitur itu.
5. Ekspor per backend tercatat (PNG + `-ref.html` per layar, atau
   previewUrl + symlink di backend C) dan perbarui index
   (`design/<project>-ref.html` atau frame `00 · Panduan`).

**Layar satu fitur harus selesai sepenuhnya sebelum fitur berikutnya
mulai.** Tidak diinterleave. Batch adalah urutan desain per-fitur yang
lengkap, bukan satu desain dari semua layar sekaligus — isolasi yang
membuat kesalahan di satu fitur tidak menjangkau fitur lain tetap
dipertahankan, hanya batas obrolan antar fitur yang dihilangkan.

### Step F3: Tulis catatannya

Satu `design/NN-<nama>.md` per fitur, format yang sama dengan mode
per-fitur (lihat **Output** di atas). Tambah satu baris per fitur di
`progress-tracker.md`: `feature NN designed, artifacts at
design/NN-*.md + -ref.html`.

### Step F4: Tinjauan tunggal — inti dari mode full

Semua layar selesai, engineer melihatnya **bersama-sama, sekali**:

- Setiap `design/NN-*.md`, digabungkan jadi satu laporan dikelompokkan
  per fitur, dengan keputusan inkonsistensi dan komponen siap pakai
  yang dipakai.
- Index (`design/<project>-ref.html`), yang
  sekarang mencatat setiap layar produk — ini satu-satunya artifak yang
  menampilkan seluruh permukaan Sekaligus, dan di sini lengkap.
- Setiap PNG atau previewUrl, satu path per baris.
- **Screenshot per artifak** (lihat "Screenshot artifak" di bawah):
  satu `design/NN-<slug>.png` per layar produk, path-nya satu per
  baris, supaya engineer melihat prototype sebagai gambar, bukan cuma
  path HTML. Backend B dan C sama: MCP tidak menghasilkan PNG per
  screen (tidak ada `export_open_design_artifact`), jadi screenshot
  dibuat dari `previewUrl` — lihat "Screenshot artifak".
- Pengingat pertukaran: layar-layar ini merefleksikan spec, bukan
  perilaku yang sudah dibangun, dan setiap fitur yang build-nya
  mengubah data model bisa membatalkan layar setelahnya.

Engineer menyetujui, meminta perubahan, atau menolak batch. Perubahan
kembali ke Step F2 untuk fitur yang terkena.

### Step F5: Kembalikan ke loop

Setelah persetujuan, produk didesain persis seperti proyek per-fitur:
langkah berikutnya adalah `/selcy-implement NN` per fitur, urutan
fitur, masing-masing di obrolannya sendiri. Orchestrator (jika dipakai)
mengambil card seperti biasa — ia tidak menjalankan `/selcy-design NN`
untuk fitur yang `design/NN-*.md`-nya sudah ada dan baris trackernya
berkata designed.

## Screenshot artifak

Lengkapilah setiap handoff design (Step 4 per-fitur, Step F4 mode full)
dengan satu PNG per layar produk — `design/NN-<slug>.png`. Deliverable
design adalah visual; path HTML saja tidak memperlihatkan hasilnya ke
engineer. **MCP Open Design tidak memiliki tool export PNG** (tidak ada
`export_open_design_artifact` — itu nama legacy, lihat B-3), jadi
screenshot selalu dibuat sendiri di kedua backend. `od export --format
image` bawaan Open Design hanya jalan di desktop runtime, jadi jangan
andalkan itu di server headless.

**Backend B dan C (Open Design):** artifaknya adalah HTML di luar repo
project SELCy (di `resolvedDir` project OD, via symlink ke `design/`).
Resolve path fisiknya (Step C5), lalu screenshot sendiri:

```
/root/.cache/ms-playwright/chromium-1248/chrome-linux64/chrome \
  --headless=new --no-sandbox --disable-gpu --hide-scrollbars \
  --window-size=1360,900 --screenshot=design/NN-<slug>.png \
  file://<realpath artifact html>
```

Windows — path ekuivalennya (diverifikasi di host Windows):
`C:\Users\<user>\AppData\Local\ms-playwright\chromium-1248\chrome-win64\chrome.exe`
— flag sama, `--screenshot` terima path Windows biasa.

Atau binary chromium headless manapun yang terpasang (`chromium`,
`headless-shell`). Gunakan ukuran jendela dari spec (default 1360×900).
Bisa resolusi tinggi (mis. 2×) untuk screenshot yang akan dibaca
engineer sebagai gambar laporan.

shortcut: 3 artifact per run, batas wajar untuk screenshot manual —
lebih dari itu, tulis loop shell satu kali, jangan per-frame fungsi
baru.

## Execution

### Step 0: Route

- Spec punya `## Design Reference`? Tidak → stop, feature ini tidak butuh
  desain. Ya → lanjut.
- Backend belum tercatat di `ui-context.md`? → **deteksi OS +
  ketersediaan** (lihat "The backend, and how to pick it"), usulkan default,
  tanyakan engineer, lalu tulis baris `design backend:`-nya. Lanjut dengan
  backend yang tercatat.
- Karya produk belum ada (`projectId` terdaftar di `ui-context.md`
  — backend B dan C sama, tidak ada `collectionId`) → ini run pertama:
  jalankan **design kickoff** (lihat bawah), bukan desain fitur.
- Karya sudah ada → desain fitur (Step 2).

### Step 1: Design kickoff (sekali per proyek)

Sekali, setelah `/selcy-sdd` selesai dan sebelum fitur UI pertama:

1. Jawab **tiga keputusan identitas visual** dulu (lihat "Identitas
   visual" di atas) — dari bidang produk, bukan dari palet generik.
   `context/ui-context.md` sudah mencatat token? Token itu adalah
   jawabannya; jangan menimpa tanpa `/selcy-sync`. Belum ada? Keputusan
   identitas ini yang mengisinya, sekali, lewat engineer.
2. Baca `context/ui-context.md` — ambil token (warna, font, radius) sebagai
   dasar design system Open Design (backend B dan C: ikat lewat
   `create_project(designSystem: "<slug>")` sekali per proyek — lihat
   Step C1 dan B-4; tidak ada tool `set_active_design_system`).
3. Buat karya produk tunggal — **satu project OD** (backend B dan C:
   `create_project` sekali per proyek SELCy, lihat Step C1) — dengan
   shell navigasi (header, sidebar, bottom-nav mobile) layar pertama,
   plus katalog komponen dasar (tombol, input, badge, card) sesuai
   token. Karya inilah pengganti "satu `.pen`" versi skill ini: semua
   layar produk berikutnya menempel ke sini, tidak pernah diganti.
   **Tidak ada `collectionId`** — itu nama MCP legacy; padanannya
   `projectId` (lihat B-3).
4. Export PNG kickoff, kirim ke engineer untuk persetujuan **sebelum**
   fitur pertama dibangun. Design system adalah kontrak; mengubahnya
   setelah 10 frame ada adalah pekerjaan besar.
5. Tulis `design/00-kickoff.md` — termasuk **Keputusan identitas**:
   asal-usul visual dari bidang produk (kalimat), kelompok cluster AI
   yang sengaja dihindari atau dipilih, dan gestur berani mana yang
   dipakai sebagai ciri. Bagian ini ditulis sekali dan dipakai sebagai
   acuan setiap layar berikutnya.

**Backend B:** ganti langkah 1–3 dengan **Step C0–C3** (alurnya sama
untuk B dan C — lihat B-1 sampai B-4: cek daemon HTTP hidup, `create_project`
dengan `designSystem` dari token `ui-context.md`, catat `projectId` di
`ui-context.md` dan `design/00-kickoff.md`). Tidak ada frame
`00 · Panduan` — peran index dipegang `design/<project>-ref.html`.
Langkah 4 (persetujuan) tetap: kirim `previewUrl` + `agentMessage`
run kickoff (shell navigasi saja) ke engineer sebelum fitur pertama
dibangun — bukan PNG, karena MCP tidak menghasilkan PNG per screen
(lihat "Screenshot artifak").

**Backend C:** ganti langkah 1–3 dengan **Step C0–C3**: cek koneksi MCP
+ akun (sampaikan plan/balance ke engineer), `create_project` (catat
`projectId` ke `ui-context.md` dan `design/00-kickoff.md`), pilih
`skillId` dan design system slug bersama engineer. Kickoff run-nya satu
`start_run` untuk **shell navigasi saja** (header/sidebar/bottom-nav),
kirim `previewUrl` + `agentMessage` ke engineer untuk persetujuan
sebelum fitur pertama dibangun. Tidak ada frame `00 · Panduan` dan tidak
ada PNG wajib — persetujuan lewat previewUrl.

### Step 2: Design the feature

1. Baca spec + `ui-context.md` + layar yang sudah ada di karya produk
   (konsistensi).
2. Terapkan quality bar (`antislop*`, `ui-ux-pro-max`, cek referensi
   komponen).
3. Generate dengan prompt multi-frame, iterate dengan `--in/--out` sampai
   frames ini benar. (Backend B: tiap screen adalah artifact baru dalam
   collection yang sama; konsistensi dijaga oleh design system +
   `screenRole`, bukan `--in/--out`. Backend C: tiap screen adalah
   `start_run` terpisah dalam project OD yang sama; konsistensi dijaga
   oleh design system slug + prompt yang menyebut screen lain, lihat
   Step C4.)
4. **Reference gate** — deklarasi pola referensi dibuat **sebelum**
   generate (lihat "Referensi adalah input, bukan pelarian" di atas —
   pola itu menjadi kerangka prompt di langkah 3). Setelah artifact
   jadi, periksa mekanis bahwa deklarasi itu bukan pajangan:

   - **Ada deklarasi?** `design/NN-*.md` untuk screen ini sudah ada
     field **Referensi yang dipakai** dengan minimal satu entri yang
     menyebut **nama repo** + **blok/pola spesifik** + **alasan**.
     Kalau field itu kosong atau hanya menyebut nama repo tanpa pola
     spesifiknya ("memakai animata" — pola mana?), itu bukan deklarasi.
   - **Pola itu muncul di artifact?** Cek bahwa pola yang dideklarasikan
     benar-benar ada di hasil: nama komponen magicui/shadcn yang
     disebut muncul di HTML artifak, atau bentuk layout yang disebut
     (mis. "bento grid 2-kolom") terlihat di struktur markup/render.
     Sebutkan titiknya — "pola X dideklarasikan, muncul di sini" —
     bukan asersi.
   - **Pelanggaran ditemukan → iterate ulang.** Maksimal 2 ronde fix
     (sama seperti anti-slop gate), lalu sisanya dilaporkan sebagai
     owed decision di handoff. **Build tidak pernah diblokir oleh gate
     ini** — tugasnya membuat keterbukaan, bukan memutuskan: kalau pola
     yang dideklarasikan ternyata tidak cocok dengan apa yang
     terbangun, itu informasi yang harus mengalir ke engineer, bukan
     alasan mengulang desain tanpa batas.

   Bandingkan deklarasi dengan source layar yang sudah ada di karya
   produk dan render
   PNG yang sudah di-export.
   Backend B: bandingkan dengan HTML yang kamu tulis sendiri — ini
   paling mudah diuji, karena pola dan artifak sama-sama milikmu.
   Backend C: bandingkan deklarasi dengan artifact setelah `get_run`
   sukses. **Jangan edit HTML-nya sendiri** — kalau pola deklarasi dan
   artifact tidak cocok, tegakkan lewat `start_run` baru yang menjelaskan
   diskrepansinya, seperti post-run anti-slop gate di bawah.
5. **Post-run anti-slop gate** — periksa artifact setelah jadi, sebelum
   langkah inkonsistensi dan export. Mekanis, bukan selera: grep
   artifact HTML / render frame untuk tanda AI-slop konkret:

   - Sintaks JS demo: `alert(`, `prompt(`, `confirm(` — harusnya toast
     atau state yang sesungguhnya.
   - Emoji sebagai ikon (🚀🎯✨🔥 di elemen markup, bukan konteks teks
     yang sah).
   - Palet default: `#6366f1`, `#8b5cf6`, `indigo-`, `violet-`,
     `purple-` — khusus ini, kecuali token `ui-context.md` memang
     menetapkan warna-warna itu.
   - Teks placeholder: `Lorem ipsum`, `John Doe`, `contoh nama`, dan
     sejenisnya.
   - Microcopy generik: `Click here`, `Submit`, `Learn more` tanpa
     kata kerja produk (`Simpan antrian`, `Kirim laporan`).

   **Pelanggaran ditemukan → iterate ulang, bukan diabaikan.** Maksimal
   2 ronde fix, lalu laporkan sisanya sebagai owed decision di handoff
   (langkah 6 tetap berjalan untuk yang lolos — build tidak diblokir
   oleh ini, tapi engineer tahu apa yang tidak bersih).

   Grep dilakukan pada source HTML artifact / render PNG;
   kategori ini hanya cek struktur, warna ekstra (mis. gradien ungu
   default) baru kelihatan di screenshot.
   Backend B dan C sama: grep artifact setelah `get_run` sukses
   (dapat source-nya lewat `get_artifact`), lalu tegakkan pelanggaran
   lewat `start_run` baru yang menunjuk pelanggaran tepat (seperti
   Step C4 butir 1). **Jangan edit HTML-nya sendiri** — kontrak "agen
   OD yang men-generate" tetap berlaku. Tidak ada
   `check_open_design_artifact` (MCP legacy) yang melakukan preflight
   mekanis untuk kamu; gate ini adalah preflight itu.
6. **Verifikasi inkonsistensi**: buka render PNG per frame, bandingkan
   field/komponen yang sama antar breakpoint. Resolve sebelum export.
   (Backend B dan C sama: baca source lewat `get_artifact` dan
   `agentMessage` + `previewUrl` dari `get_run` untuk mengecek hasil
   tiap run; buka `previewUrl` di browser untuk lihat render aktual di
   tiap breakpoint. Kalau perlu, iterate dengan prompt baru — jangan
   edit HTML-nya sendiri.)
7. Symlink `-ref.html` (backend B dan C): artifact sudah ditulis agen OD
   ke project OD-nya — tugasmu hanya symlink ke `design/` (lihat Step C5).
   PNG per frame tidak di-export MCP; lihat "Screenshot artifak" untuk
   cara membuatnya dari `previewUrl` saat dibutuhkan.
8. Update index
   `design/<project>-ref.html` (backend B/C) agar tetap menjadi indeks yang
   akurat.

### Step 3: Write the note

Tulis `design/NN-<nama>.md` (lihat format di atas). Update
`progress-tracker.md` satu baris: feature NN designed, artifacts at
`design/NN-*.md` + `-ref.html`.

### Step 4: Handoff

Kirim PNG + `-ref.html` ke engineer (MEDIA: paths, satu per baris).
Backend B: PNG per screen + `NN-<slug>-ref.html` + index
`<project>-ref.html`; **tidak ada PDF** — kirim PNG
saja. Sebut path asli artifact di `resolvedDir` project OD (dari
`get_project`, format `<OD_DATA_DIR>/projects/<projectId>/<file>`)
**dan** linknya di `design/` (keduanya valid; engineer bisa pakai
salah satu).
Backend C: kirim `previewUrl` (URL **lokal daemon**, berlaku untuk sesi
daemon ini saja — ingatkan engineer untuk membuka via `get_run` lagi
kalau sudah restart) + symlink `design/NN-<slug>-ref.html` +
`agentMessage`. **Tidak ada PNG wajib** — kirim
previewUrl + symlink saja. Sebut `projectId` dan `artifactRef` juga,
supaya engineer bisa membuka ulang artifact-nya. Lalu screenshot artifak
HTML-nya (lihat "Screenshot artifak") dan kirim PNG-nya juga — previewUrl
daemon tidak permanen, PNG-nya yang bisa engineer lihat kembali. Pengiriman tidak pernah otomatis: skill wajib menulis pesan ini,
satu path per baris, di akhir setiap run. Tanpa pesan ini, engineer tidak
menerima apa-apa.
Lapor: frame apa yang dibuat, keputusan inkonsistensi apa yang diambil,
komponen siap pakai apa yang dipakai, dan tidak ada langkah verifikasi yang
dilewati. Next step selalu: `/selcy-implement NN` di chat baru.

**Hasil dulu, saran belakang.** Bagian pertama pesan handoff adalah bukti
karya — artifak, verifikasi, keputusan yang diambil. Saran langkah
selanjutnya, ide perbaikan, atau pertanyaan eksplorasi datang **setelah**
hasil disampaikan, atau tidak sama sekali kecuali diminta. Engineer yang
menerima saran sebelum melihat hasilnya akan menanyanya sebagai jika saran
itu lebih penting dari karyanya — dan pertanyaan yang seharusnya tentang
hasil berubah menjadi pertanyaan tentang mengapa skill melompat ke depan.

## What this skill never does

- Never membuat artifact per halaman di luar karya tunggal — satu
  produk, satu karya: **satu `projectId`** (backend B dan C sama),
  tidak pernah project OD lepas per screen. Tidak ada
  `collectionId`.
- Never membiarkan Open Design memakai token acak — selalu lewat design
  system yang dibangun dari `ui-context.md` (backend B) atau design
  system slug OD yang dipilih bersama engineer (backend C).
- Never menulis artifact Backend B di luar project OD-nya — artifact
  yang ditulis agen OD hidup di `resolvedDir` project itu (dari
  `get_project`), bukan di folder `.open-design/` (itu path lama
  backend pen.dev yang sudah diganti; lihat "Portability").
  `design/` hanya diisi via symlink
  (atau copy fallback yang dicatat), tidak pernah artifact asli. Backend
  C: artifact ditulis agen OD ke project OD-nya — kamu tidak pernah
  menulis artifact ke `design/` selain via symlink.
- Never menulis HTML sendiri di backend B maupun C — itu pekerjaan
  agen OD (agentId dari `list_agents`, dipilih daemon). Kamu
  `start_run` + poll + baca hasil. Menimpa hasil dengan
  `write_file`/`create_artifact` adalah pelanggaran kontrak pipeline OD
  dan menghancurkan kualitas desain.
- Never melanjutkan saat frame kontradiktif — resolve di sini, bukan di build.
- Never mengABAIKAN quality bar (antislop, aksesibilitas, touch target).
- Never mengedit `ui-context.md` langsung — perubahan token adalah
  keputusan engineer, lewat `/selcy-sync`.
- Never menulis kode aplikasi — itu `/selcy-implement`'s.
- Never mengubah nama artifak (`design/NN-*.md`, `-ref.html`, PNG) —
  tujuh skill lain bergantung pada kontrak itu di ketiga backend.

## Portability

Any Agent Skills client on macOS, Linux, Windows. Backend B needs the Open
Design MCP (VS Code, opencode, atau agent lain yang mendukung MCP) di
Windows. Artifact yang ditulis agen OD hidup di direktori project OD
(`get_project.resolvedDir`, format `<OD_DATA_DIR>/projects/<projectId>/`)
— bukan di folder `.open-design/` seperti versi skill sebelumnya
menulis (itu path lama backend pen.dev yang sudah tidak dipakai).
Backend C
needs daemon Open Design berjalan di host Linux dan MCP terkoneksi dari
sesi agen — artifact ditulis ke `<OD data dir>/projects/<projectId>/` (di
host ini `/root/open-design/.od/`), dan kontrak `design/` dijaga lewat
symlink.

Salah satu harus ada — **tidak ada backend lain**: pen.dev CLI sudah tidak
digunakan dan bukan alternatif. Backend mana yang dipakai dicatat di
`ui-context.md` (baris `design backend:`), dipilih lewat deteksi OS +
ketersediaan (lihat "The backend, and how to pick it"). Symlink butuh
Developer Mode atau hak admin di Windows; Git Bash `ln -s` berjalan tanpa
keduanya. Di Linux `ln -sfn` berjalan tanpa hak khusus. Shell snippets are POSIX
reference, not literal scripts.

**Dua dependensi yang tidak ada di repo ini — dan keduanya adalah
gerbang, bukan catatan kaki.** Selain backend, ada dua hal yang
diasumsikan ada di profil pelaksana (Hermes) dan **tidak terbawa saat
skill ini dipasang di tempat lain**. Keduanya **diperiksa sebelum
generate dimulai, bukan di akhir laporan**: run yang tidak memeriksa
sudah menghabiskan puluhan frame sebelum mengetahui bahwa quality bar
yang menulisnya tidak ada.

1. **Profil antislop** — `antislop`, `antislop-ui`,
   `antislop-layoutmobile`, `antislop-copywriting`, `ui-ux-pro-max`
   (Step 2 butir 2 dan 5). **Periksa keberadaan profil ini sebelum
   Step 2.** Tanpa profil ini, quality bar yang dijalankan hanya yang
   tertulis di skill ini — kerangka paling minimal, bukan yang
   dirancang. Itu bukan mode terdegradasi yang didiamkan: **hentikan
   dan katakan**, karena perbedaannya bukan kuantitas pemeriksaan
   melainkan kelas hasil — profil minimal tidak akan menangkap kelas
   pelanggaran yang dirancang untuk ditangkap, dan setiap frame yang
   dihasilkannya terbaca seolah-olah lulus gate utuh. Saat memasang
   skill ini di profil lain, katakan hal ini secara eksplisit; jangan
   biarkan pemasang mengira quality bar utuh.
2. **Repo referensi desain** — `references/design-inspiration.md`,
   `references/magicui-components/`, dan repo lokal lainnya
   (`awesome-design-md`, `animata`, `shadcn-ui`, dan kawan-kawan,
   defaultnya di `~/.hermes/profiles/selcy/cache/design-refs/`, atau
   `HERMES_DESIGN_REFS` bila profil menyimpannya di tempat lain).
   Repo lokal itu tidak dikirim bersama skill. **Periksa direktori
   itu bisa dibaca sebelum Step 2.** Tanpa mereka, aturan
   "minimal satu pola referensi" (reference gate, Step 2 butir 4)
   tidak bisa dipenuhi — tidak ada yang bisa dideklarasikan, dan
   reference gate menjadi gate yang tidak bisa menyala, bukan gate
   yang dilewati: **hentikan dan katakan**, jangan generate tanpa
   referensi lalu tulis di laporan bahwa gate "tidak berlaku".

Mengabaikan kedua dependensi ini membuat skill ini terlihat portabel
padahal kualitasnya bergantung pada hal-hal yang tidak tercantum di
sini. Sebuah run yang melanjutkan tanpa profil antislop atau tanpa
repo referensi menghasilkan artifak `design/NN-*.md` yang formatnya
sama dengan artifak yang sah — dan itulah bahayanya: downstream
(`/selcy-implement`, `/selcy-check`) tidak bisa membedakannya. Gate di
sini memutuskan, bukan memberi tahu.

**Bentuk pemeriksaan:** untuk tiap dependensi, sebut nama yang
diperiksa, hasil yang diamati (ada/tidak ada, path yang dilihat), dan
keputusan yang diambil. Pemeriksaan yang dilaporkan sebagai "asumsi
tersedia" adalah pemeriksaan yang tidak terjadi.

