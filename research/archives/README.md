# 🗜️ Archived research propositions (TOML originals, 2026-12-24)

`propositions-toml-2026-12-24.tar.gz` holds the 64 pre-registered `research/<study>/propositions.toml` files (422 propositions) byte for byte, at their original paths. Nothing reads them any more: each study's `*_math.py` judges its own checks, and no script, test, workflow or result records their path or SHA-256. New propositions are written in TOON ([docs/propositions.md](../../docs/propositions.md#writing-propositions-in-toon)); these originals are not converted.

- 📌 Source: Aoi `main` at `bfc5d39ebeef6a4a378c56c37a6a667fbad33436` (each file is also `git show bfc5d39e:research/<study>/propositions.toml`).
- 🧾 Format: gzip-compressed POSIX tar (stdlib `tarfile`), members sorted by path, mode 0644, owner 0, mtime of that commit.
- ♻️ Restore all, from the repository root: `tar xzf research/archives/propositions-toml-2026-12-24.tar.gz`
- ♻️ Restore one: `tar xzf research/archives/propositions-toml-2026-12-24.tar.gz research/euler-formula/propositions.toml`
- ✅ Each member must match the SHA-256 below (`tests/test_proposition_files.py` checks this and loads every member).

Kept as TOML in place (still read by judges, tests or recorded hashes): `cycles/c001-chunichi/**`, `cycles/c002-gohantrust/monthly/*`, `cycles/c003-outlets/propositions*.toml`, `research/gpt-r001-score-allocation/tail_propositions.toml`.

| study | member | sha256 | propositions | first | last |
|---|---|---|---:|---|---|
| action-principle | research/action-principle/propositions.toml | fd7ca2029175e4c0d8376a4742dfeb97e348033de22fff65c3b48b11ecce991b | 5 | A1 | A5 |
| afir | research/afir/propositions.toml | cf5523ae697d0f12dd304db31912b2fd6ae4a6f32d54f4150aa69da6f6555789 | 5 | AF1 | AF5 |
| belt-launcher | research/belt-launcher/propositions.toml | ec5568618fa0216ffe4b6344a5748ae0e404b9eda11dc3cf094d017a7ead50d4 | 7 | B1 | B7 |
| bernoulli-streamline | research/bernoulli-streamline/propositions.toml | fda64cc8e23dab29a18dfcbd00bb6fcb32612ae572838bf3f67656c3c1c00fca | 7 | B1 | B7 |
| billiard-unfolding | research/billiard-unfolding/propositions.toml | 724c6b5b9c6ce78ecc5efa9e17f4ca87293c746ed65a8b201ca567be95cd0832 | 6 | B1 | B6 |
| calculus-topics | research/calculus-topics/propositions.toml | 98f857d27f60f227827f6a6582ee993e77c5ae460bbff4fc93897ce3816ee2db | 8 | T1 | T8 |
| cardan-hypocycloid | research/cardan-hypocycloid/propositions.toml | 832f60a023d7086c46ec566c7dc050f0daf820328db79ab158a595cb2bc0a8a4 | 4 | H1 | H4 |
| circle-of-apollonius | research/circle-of-apollonius/propositions.toml | bf4fafde83ea401ed01ed6d5b00fa78cdb7a46479a89c15587a2f2f756df27dc | 7 | AC1 | AC7 |
| concentration-formulas | research/concentration-formulas/propositions.toml | e16f77866e412cd3a91bd23fb0a37a6540c77759224a5126ae259890120274c6 | 6 | C1 | C6 |
| cylindrical-coordinates | research/cylindrical-coordinates/propositions.toml | deea2bb604472839a9ccc8f6cc9414a3b88d7cbad154adacfe3a056856e1bde1 | 6 | C1 | C6 |
| deep-learning-formulas | research/deep-learning-formulas/propositions.toml | 49ac8ad64ee1e16ab2014a5a986c77e434f81b4ae5ec859b09a209a291dfc3fa | 7 | D1 | D7 |
| einstein-predictions | research/einstein-predictions/propositions.toml | 39c0865f752bd2c15fea57cdef10ef3310d37e46e41ec148b70d0bbcfe094f82 | 6 | E1 | E6 |
| entrance-exam-math | research/entrance-exam-math/propositions.toml | cb347c488f56ac5c271c58ebb0e0ca98cd84f21c2c50665e1c59f82bcf965f40 | 20 | EM1 | EM20 |
| euler-formula | research/euler-formula/propositions.toml | 208d90a669ae06bdf617354304374ccebcc600dd09af8a15a3ed5b2eaecbbefa | 5 | E1 | E5 |
| faraday-induction | research/faraday-induction/propositions.toml | add218c609e55b078dbad17516b1ce77697880ed3be1539c1b13c47d5f3e10ab | 5 | FI1 | FI5 |
| five-magic-experiments | research/five-magic-experiments/propositions.toml | 9ce61e10632aa3f66cc9d04c9052d423de475241f7f0f7cc748dd6983d3530e7 | 3 | FM1 | FM3 |
| fourier-square | research/fourier-square/propositions.toml | 6c3748b5d0cf320e43c50e82906da991390526c42a9fe6cf9afa86d4f9982017 | 4 | FS1 | FS4 |
| free-schrodinger-packet | research/free-schrodinger-packet/propositions.toml | e502e34a018fd2fd8a9e1c9e880601bbccfb687fd30942b9b5f853624295c54f | 7 | SP1 | SP7 |
| fresnel-spiral | research/fresnel-spiral/propositions.toml | 8d91b87c578f9615b3ae811c5769075e9b087c55458a5b271d7b794680b922ad | 6 | FS1 | FS6 |
| gamma-function | research/gamma-function/propositions.toml | 986ce3afed779f67c3664b63a2a8452296014cac8b9395b4fd7202b9cfb5a7d7 | 5 | GM1 | GM5 |
| geared-five-bar | research/geared-five-bar/propositions.toml | 06b6578f0ed0a5337828020ddd6dae1b3ac8c4b3b9db36496a6c1895b9625e1b | 4 | G1 | G4 |
| golden-spiral | research/golden-spiral/propositions.toml | 4278cb22524d71ca487b64cc7b898016f9d77bb11abd2c460ac8ead6fd1da499 | 5 | GS1 | GS5 |
| hamilton-algebra | research/hamilton-algebra/propositions.toml | b42557b28c75bb9a362db5ce32720c791aa8e0ff6020a88c32582e0c77e937fa | 4 | H1 | H4 |
| hydrogen-orbitals | research/hydrogen-orbitals/propositions.toml | 3ede79a3ada6e5fee1120c810c20121ad9884a74696fd4101294f2d35056b34f | 3 | HO1 | HO3 |
| integral-transforms | research/integral-transforms/propositions.toml | 11c8c18dc21282d84d464a035f114a675a229498ac8dcb819c8b87dce8c6bff2 | 8 | IT1 | IT8 |
| integral-types | research/integral-types/propositions.toml | e37f5d0da9374b1e20b344c49b248f1e0a04810a28dc82d846f7ecab0a91086a | 6 | I1 | I6 |
| jacobian-hessian | research/jacobian-hessian/propositions.toml | fcad9c03af075bfb9e0ef41fff628a7325b3739808529562c6e8df223af80483 | 13 | JH1 | JH13 |
| joint-step | research/joint-step/propositions.toml | 10f8febc2609a4e48c48eecbc814596f4a308b1578f214bd0fcd6f68e4eef738 | 3 | JS1 | JS3 |
| kelvin-wake | research/kelvin-wake/propositions.toml | 8b19a1f094d44bfc0b9ea1c19beed18fb705d36362d647fc5f84d5cd3ab96918 | 3 | KW1 | KW3 |
| kirchhoff-linear | research/kirchhoff-linear/propositions.toml | f058f883cebfec508a8d0520fa98d87a045fb42ca00565e5387c4b2b446c306b | 4 | K1 | K4 |
| klein-gordon-dispersion | research/klein-gordon-dispersion/propositions.toml | c5e900411c4e27ccf3c0e1c8b2d175a362de6e34b5a369960a92d104e67b757c | 5 | K1 | K5 |
| linear-algebra-ml | research/linear-algebra-ml/propositions.toml | d06134b00ab920032640fc45ece424e24df4b958a8bd0475752f848811ccc7dc | 8 | L1 | L8 |
| matrix-factorizations | research/matrix-factorizations/propositions.toml | 51581363abb6038f38e4acd514951a3a6e47ea79914480098fda7743cde874e1 | 4 | MF1 | MF4 |
| measure-space | research/measure-space/propositions.toml | 16df40c8b59da9757f174714b78f1968693c4282d86f4e125bc3332a4659df5d | 4 | M1 | M4 |
| music-network | research/music-network/propositions.toml | 12a31574c5df8c52446ccd4067e1e8c37561889080b6d3c5d8738d296586f3dd | 15 | M1 | M15 |
| nautilus-triad | research/nautilus-triad/propositions.toml | c481261e0c9d6965f49e75640b807e0efb390d3f7f8f3770bf8ccc7e9371662b | 3 | NT1 | NT3 |
| neural-architectures | research/neural-architectures/propositions.toml | 98596fc39b93156d200b9cd78fe6286ebf6dbe1a4aaba5d9e6e21272e3df7801 | 8 | N1 | N8 |
| physics-root-identities-2 | research/physics-root-identities-2/propositions.toml | 9178b610fb56ab981e88822aae532645eadf29ee07d8eb28b142838294f001d0 | 15 | PR2I1 | PR2I15 |
| physics-root-identities-3 | research/physics-root-identities-3/propositions.toml | 43d4cf3cf6976e08c4fc711148342edc521d154eaac921600a7bcaa592d73d9f | 22 | PR3I1 | PR3I22 |
| physics-root-identities-4 | research/physics-root-identities-4/propositions.toml | 6586891b7188db961da6e4227da710878dd075ff3fa68b11c4bcfba880d11201 | 7 | PR4I1 | PR4I7 |
| physics-root-identities-5 | research/physics-root-identities-5/propositions.toml | 9e40fcbdaf30422e4b1f1a964525fd062298082c074c256c018571c3f554391f | 12 | PR5I1 | PR5I12 |
| physics-root-identities | research/physics-root-identities/propositions.toml | b130f94726bf0b629c48fad10bffb908c8416c1626862f4357c7b96e921927b8 | 9 | PRI1 | PRI9 |
| pi-irrational-orbit | research/pi-irrational-orbit/propositions.toml | 42fe4141576a13b23c328d57f1f349106e66b3a0f18e20b947d4d7b4f695639b | 4 | P1 | P4 |
| poisson-ratio | research/poisson-ratio/propositions.toml | 740979a8b551760e8c09de70665f72d8627983bfeb15c181b085f0a5ab4a557b | 4 | PR1 | PR4 |
| quarter-turn-tile | research/quarter-turn-tile/propositions.toml | a72d7e7ba5dbb5bfab82c99a7875e7f435434c7f5c3027769b4369f2e56857fd | 5 | QT1 | QT5 |
| radiation-shield | research/radiation-shield/propositions.toml | 1c570fd8938090a70a95b7c37fb30dfa3b77be30c85b76bd2e34d92b6e44e762 | 4 | RS1 | RS4 |
| random-walk-recurrence | research/random-walk-recurrence/propositions.toml | ed5d1448b3c5e83df1897ff87c610887fa37ff5d3f7d878cb6deeef81f61d620 | 11 | RW1 | RW11 |
| red-blue-matching | research/red-blue-matching/propositions.toml | 173db573dd3a8e4ffffaa8407cfd768bccb447e6c8b6a27a544fd7a12ec0f4d0 | 8 | N1 | N8 |
| residue-theorem | research/residue-theorem/propositions.toml | ef65fde630ac0ab1283e11db2d99fb01feac37c98e282ec17c1a121afc3df7d4 | 4 | R1 | R4 |
| riemannian-metric | research/riemannian-metric/propositions.toml | fa4fb6272779fb7de3e5b329d550118cc2dc701612549fedd71f67a2ccc03e55 | 6 | R1 | R6 |
| rotational-damping | research/rotational-damping/propositions.toml | 417e712aef1591c6b293e21e2345098c88235df9565030717db4db95a636da1f | 6 | RD1 | RD6 |
| rutherford-scattering-math | research/rutherford-scattering-math/propositions.toml | 336bc196de4d060e7557285a693ff5c8c00a07ded11e6856803c14ecc01387ec | 6 | R1 | R6 |
| shape-wave | research/shape-wave/propositions.toml | c0212f53827f3722ebf8bd8c33c04298c2cfc220fdd40c9295efb75f651223c1 | 4 | SW1 | SW4 |
| sigmoid-neuron | research/sigmoid-neuron/propositions.toml | 4a15fd58086481f866aa0094c624bb588856759dfc224995d3bc40460a809a18 | 4 | S1 | S4 |
| six-dof-rigid-body | research/six-dof-rigid-body/propositions.toml | 286e660224b59d9ce6c6a529a30490f9f1d2c077751c6c9116cb241d40537b57 | 6 | D1 | D6 |
| sphere-surface-element | research/sphere-surface-element/propositions.toml | e5dfd3811f26c7df3eb5a2ef246ccb53de89e2d0c184d6806d913ac903a888d4 | 4 | SE1 | SE4 |
| sports-gravity | research/sports-gravity/propositions.toml | 994171d871f3709c8c299a6175859b9f12041c76156959a795f91153ca8fbdcc | 4 | SG1 | SG4 |
| symbolic-syntax | research/symbolic-syntax/propositions.toml | c6fb5ed88d107aad3ccf1ca9a625987f2c49420eec11e4719a88defba74043af | 9 | S1 | S9 |
| taut-string | research/taut-string/propositions.toml | c5a963e208cadd8d5757e7fbd51b6edcb131b60bceb3ea229bb08fa5a0170809 | 7 | T1 | T7 |
| tennis-racket | research/tennis-racket/propositions.toml | 6bd6fb16fbb15cc1b7e940fb0fbdde845aa30962f9cc3c20c6d6455f40776aab | 7 | TR1 | TR7 |
| tetromino-group | research/tetromino-group/propositions.toml | 0d8a972d3edf99437bf82a0f56b29d1c59a9269643d5ee0fda0e1d811011f89c | 5 | T1 | T5 |
| trig-core | research/trig-core/propositions.toml | e64a1e29a684d1fd17e554a574c7e0ec4832a65669e7763bf046464027dee434 | 9 | G1 | G9 |
| vector-derivatives | research/vector-derivatives/propositions.toml | 0604ce713f9366a5236e961023a9ea7ba20ba654bc812c6e0b1ad2315ecd4982 | 5 | V1 | V5 |
| wave-interface | research/wave-interface/propositions.toml | fe7c8d61fec796c0aefc9bd2cfd834b83cb13e12f142ac179e0516e4c2923bca | 6 | WI1 | WI6 |
