# Open Design — jebakan yang sudah dibayar mahal

Backend C (daemon Linux + MCP). Tiap bagian satu masalah + cara
mengenalinya + jalur yang terbukti. Baca saat backend C dipilih; jangan
menghafal, jangan membaca semuanya sebelum run.

## 1. `od export --format image/pdf` — hanya jalan di desktop runtime

`od export <file> --project <id> --format image --out <path>` ada di
daemon CLI dan kelihatan seperti jalur resmi untuk PNG. **Di server
tanpa desktop app, ini pasti gagal** dengan:

```
UPSTREAM_UNAVAILABLE: desktop renderer unavailable: connect ENOENT <path>
```

Komentar source-nya menulisnya polos: *"screenshot export is only
available in the desktop runtime"*. Export image/PDF/PPTX
menjalankan renderer Electron via unix socket
`/tmp/open-design/ipc/<namespace>/desktop.sock` — server headless tidak
mempunyai socket itu, dan error-nya tidak menjelaskan bahwa socket itulah
yang hilang.

**Jalan yang terbukti:** screenshot artifact HTML pakai binary chromium
headless (lihat "Screenshot artifak" di SKILL.md).

Kenapa bukan `od export` dengan Xvfb: Electron + Xvfb di host yang
sudah menjalankan daemon adalah tumpukan tiga proses untuk satu PNG.
Chromium playwright yang sudah di-cache adalah satu command.

## 2. `strategyTask.route: "full_plan"` — label kebijakan, bukan janji 2-run

**Koreksi yang terverifikasi** (daemon Linux source install,
od-next-strategy v3.3.8, Des 2026): `route: "full_plan"` muncul pada
**run biasa yang langsung menghasilkan artifact dalam satu run** —
`artifactCount: 1`, `deliverableValid: true`, `inputStage: "request"`,
`display.runIds` berisi **satu** run, `settlementReason: "ended"`,
`executionIntent: "produce"`, tanpa `nextRunId` di `display`.
Versi skill sebelumnya menulis bahwa `route: "full_plan"` selalu
berarti rencana 2-run — **klaim itu salah** dan membuat engineer
menunggu run kedua yang tidak datang.

**Tanda yang benar untuk 2-run sebenarnya:** `display.runIds`
panjangnya **> 1** + `display.currentRunId` berpindah ke runId baru
(`inputStage: "production"`), dan run pertama `artifactCount: 0` +
`deliverableValidation: "no_artifact"`. **Itu bukan kegagalan** —
poll ke runId baru itu sampai terminal. Memulai `start_run` baru
menggandakan kerja dan merusak rantai percakapan.

**Kapan 2-run dari klien MCP eksternal** (Hermes atau agent lain yang
memanggil tool `mcp__open_design__*`; payload run menunjukkan
`clientType: "external_mcp"`): kadang chain produksi tidak spawn
otomatis — run pertama terminal tanpa run kedua dan tanpa artifact.
Menunggu tidak memproduksi apa-apa.

**Jalan yang terbukti (klien eksternal):** `start_run` sekali lagi di
conversation yang sama — prompt cache masih panas (cache hit ~79%),
murah — dengan perintah produksi eksplisit: *"ini perintah produksi,
bukan permintaan rencana — tulis artifact-nya di run ini, jangan emit
production-ready marker"*. Agen mengambil jalur bounded direct edit
dan artifact lahir di run itu.

Kenapa: agen OD mempertimbangkan rencana-vs-produksi setiap turn.
Prompt "buat screen X" dari klien host dijalankan host-nya sebagai
turn berikutnya; dari klien eksternal tidak ada turn berikutnya, jadi
prompt harus memerintahkan produksi dalam satu turn.

shortcut: 2 permintaan ulang untuk membuat artifact lahir — setelah
itu masalahnya ada di prompt, bukan di daemon; jangan restart daemon,
tidak membantu.

## 3. Polling — `status: running` + file statis bukan hang

`get_run` setiap 30–60 detik. File artifact yang tidak berubah
ukurannya dalam beberapa menit pertama adalah agen berpikir, bukan
hang — `cancel_run` karena tidak sabar membuang run yang sebagian
sudah benar. Sinyal nyata: log perubahan `events.jsonl` di
`<OD data dir>/runs/<runId>/events.jsonl` tumbuh (62KB → 100KB →
180KB teramati saat agen menulis CSS).

5–30 menit per run adalah rentang resmi. `agentExecutionDurationMs`
+ `totalDurationMs` di `executionDiagnostics` menunjukkan skala
sebenarnya saat run selesai.

## 4. Biaya inertness — plan/balance di `get_vela_login_status` bukan billing

`plan: free` / `balance: $0` di `get_vela_login_status` sering
dibaca sebagai "OD akan gagal di run besar". Login daemon itu
untuk autentikasi daemon, bukan billing inferensi. Inferensi ikut
model yang dikonfigurasi daemon
(`agentModels.<agentId>.model` di `<OD data dir>/app-config.json`).
Nilai `custom:omniroute:…` berarti arus ke endpoint sendiri.
Sampaikan hanya kalau mencurigakan (plan cloud aktif padahal yang
dipakai model local).

## 5. Nama tool yang salah — MCP lama vs MCP yang sebenarnya

Diverifikasi terhadap pemasangan Windows (daemon 0.27.3) dan daemon
Linux: MCP Open Design memiliki 22 tool — `list_projects`, `get_project`,
`create_project`, `delete_project`, `list_files`, `get_file`,
`get_artifact`, `create_artifact`, `write_file`, `delete_file`,
`search_files`, `get_active_context`, `list_skills`, `list_plugins`,
`list_agents`, `collect_brief`, `confirm_brief`, `start_run`,
`get_run`, `cancel_run`, `get_vela_login_status`, `start_vela_login`.

Jangan mencari tool `register_open_design_artifact` /
`prepare_open_design_brief` / `check_open_design_artifact` /
`export_open_design_artifact` / `create_open_design_design_system` /
`set_active_design_system` / `list_open_design_skills`. Itu nama dari
MCP Open Design lama (legacy); MCP yang sebenarnya memiliki
`create_artifact`, `collect_brief`, `start_run`, `get_run`,
`get_artifact`. `collectionId` pun tidak ada — padanannya
`projectId`. Design system diikat lewat
`create_project(designSystem: "<slug>")`, bukan tool terpisah.

`list_skills` bisa mengembalikan `skills: []` di beberapa pemasangan
(termasuk host Windows yang diverifikasi) — lanjut tanpa `skillId`
(`start_run` tanpa `skill` memakai default daemon).

`list_agents` mengembalikan CLI yang terdeteksi di `PATH` (`claude`,
`opencode`, `copilot`, `byok-*`), bukan agent internal bernama
`hermes`. `app-config.json` (`agentId`) memilih yang menjalankan
`start_run` — **default: jangan kirim `agent` dari skill ini.**
Pengecualian: `AGENT_AUTH_REQUIRED` (lihat bagian 7).

## 6. `.od-frames/` bukan penyimpanan hasil

Folder `.od-frames/` di project OD berisi template frame kosong
(`android.html`, `iphone.html`, `neutral.html`, `layout.css`) —
bukan preview bawaan artifact yang sudah dibuat. Jangan mengharapkan
PNG artifact di sana; screenshot sendiri.

## 7. `AGENT_AUTH_REQUIRED` — agent pilihan daemon tidak ter-autentikasi

Terkadang daemon memilih CLI yang `start_run`-nya langsung gagal:

```
status: "failed"
errorCode: "AGENT_AUTH_REQUIRED"
failureCategory: "auth"
failureAction: "login"
retryable: false
agentId: "claude"
```

Penyebab (terverifikasi daemon 0.27.3 host Windows): CLI `claude`
memakai custom Anthropic endpoint yang belum ter-autentikasi;
pesan inner agent: *"Not logged in · Please run /login"*.
`retryable: false` — memperbaiki prompt tidak menolong.

**Jalan yang terbukti:** `start_run` ulang dengan `agent:
"<agent lain dari list_agents>"` (di host ini `opencode` berhasil).
Daemon menerima parameter `agent` dan meng-override pilihan
`app-config.json`. Permintaan `agent` yang tidak ada di
`list_agents` akan ditolak daemon.

## 8. `get_artifact` butuh `entry:`; `entry_missing` bukan kegagalan run

Dua fakta yang berpasangan (diverifikasi daemon 0.27.3 host Windows):

1. **Daemon tidak memelihara `metadata.entryFile`** untuk artifact
   yang ditulis agen. `get_project` mengembalikan `entryFile: null`
   pada project multi-artifact yang sehat — konstan, bukan error.
   Konsekuensi: `get_artifact(project: ...)` **tanpa `entry:`**
   gagal: *"no entry file: pass entry=\"...\" or set the project's
   metadata.entryFile"*. Selalu kirim `entry:` — nilainya dari
   `get_run.artifactPaths[0]` run terbaru.
2. **`deliverableValidation: "entry_missing"` pada run sukses
   bukan kegagalan.** Terjadi saat run menulis screen **kedua** ke
   project yang sudah punya artifact — tidak ada entry tunggal.
   Penanda sukses yang benar: `status: "succeeded"` +
   `artifactPaths` berisi file yang diminta + file itu ada di
   `resolvedDir`. Jangan mengira run gagal dan memulai `start_run`
   baru — artifact-nya sudah ada.

Kombinasi tipikal: run ke N di project multi-screen →
`deliverableValid: false` + `entry_missing` + `agentMessage`
menyebutkan file yang ditulis. Itu keadaan normal, lanjut ke
Step C5.
