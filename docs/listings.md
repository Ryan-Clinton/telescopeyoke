[README](../README.md) · [All docs](README.md) · [Validation](validation.md)

# Where TelescopeYoke is listed

Where people looking for astronomy software can find it, what each entry
says, and where it stands. Every entry says only what
[Validation](validation.md) says is proven. Kept up to date as entries are
accepted or turned down.

## Entry pages on the project's site

One page for each kind of reader. Each shows a real output, how to install
it, and how far it is proven:

| Page | For | Proven |
|---|---|---|
| [Home page](https://ryanclinton.uk/projects/telescopeyoke/) | anyone | links to those below |
| [Operate it by conversation](https://ryanclinton.uk/projects/telescopeyoke/operate-by-conversation/) | someone who wants to run a telescope from an ordinary Claude or ChatGPT chat | whole nights by real chats on a simulated telescope; a real one can only be asked |
| [NINA and PHD2 night analysis](https://ryanclinton.uk/projects/telescopeyoke/nina-phd2-night-analysis/) | someone whose nights NINA (or SGP, APT, Ekos) and PHD2 already run | the companion's full report on another observatory's published NINA 3.2 and PHD2 night (read offline); never yet live beside anyone else's observatory |
| [SynScan automation](https://ryanclinton.uk/projects/telescopeyoke/synscan-automation/) | someone with a Sky-Watcher SynScan mount | one EQ3 Pro, through its handset, the Wi-Fi adapter and an EQDIR lead |
| [ASCOM Alpaca](https://ryanclinton.uk/projects/telescopeyoke/ascom-alpaca/) | someone with ASCOM drivers | ASCOM's own simulator only; no real device |

**All five are published and live** on ryanclinton.uk, TelescopeYoke's
only public home (7 December 2026: the copies GitHub Pages served from
`docs/` were switched off). Publishing them, and the site's own upkeep (its
sitemap, indexing, Search Console), is done with the rest of the author's
site, not in this repository.

## GitHub

The repository's description leads with operating the telescope through
conversation (a coding agent on real nights, an ordinary chat on a simulated
telescope so far) and names the SynScan mounts and the established programs it
works with (KStars/Ekos, INDI, PHD2, Siril). Its 20 topics include
`astrophotography`, `synscan`, `skywatcher`, `eq3`, `telescope-mount`,
`plate-solving`, `observatory-automation`, `astronomy-software`, `indi`,
`nina`, `phd2`, `ascom-alpaca`, `autoguiding`, `claude-code` and
`model-context-protocol` (read-only on a real telescope). EQ5, HEQ5 and EQ6
are not topics: nobody has tried them. `python`, `linux` and `windows` are
left out: GitHub shows the language, and the README the systems.

## Directories

| Where | What was sent | Date | State |
|---|---|---|---|
| [Awesome Astrophotography](https://github.com/lunohodov/awesome-astrophotography), a curated list of astrophotography software | The companion, under Software, Other ([pull request 34](https://github.com/lunohodov/awesome-astrophotography/pull/34)) | 20 November 2026 | waiting for the maintainer |
| [INDI's list of clients](https://indilib.org/about/clients.html) | TelescopeYoke as a client of INDI camera drivers ([pull request 14](https://github.com/indilib/indi-website/pull/14) to indilib/indi-website) | 20 November 2026 | **listed** since 22 November. Its main link goes to the old GitHub Pages address, which has answered 404 since Pages was switched off on 7 December; the row's link to this repository works |
| The same INDI row, brought up to date | The link to ryanclinton.uk, and what has been added since ([pull request 15](https://github.com/indilib/indi-website/pull/15)). Its text is itself behind: it says the mount goes through the handset or Wi-Fi adapter, and since 22 December the author's goes through INDI's EQMod | 7 December 2026 | waiting for the maintainers |
| [Astrophysics Source Code Library](https://ascl.net) | Nothing: it lists code used in research that has appeared in, or been submitted to, a peer-reviewed journal, and none from TelescopeYoke has yet | | Possible once a result (a nova, a transit timing, a variable star) is written up and submitted; the code behind that paper could then be listed |

Each entry says the author wrote it, and how far it has been tried.

## Downloads

Release [0.5.0](https://github.com/Ryan-Clinton/telescopeyoke/releases/tag/v0.5.0)
(23 December 2026) is the current download. 0.4.1 (20 November) was the
first with the companion, Alpaca and PHD2; 0.4.2 adds the refusal of a
GoTo by name within 40° of the Sun, so no entry above should lead to 0.4.1.
