# Changelog

## [0.5.6](https://github.com/megageek/nutripoints-homeassistant/compare/v0.5.5...v0.5.6) (2026-12-21)


### Features

* expose weighing-session-ended automation trigger ([be12952](https://github.com/megageek/nutripoints-homeassistant/commit/be12952c6a62773a494553e4f63ed32db335fc09)), closes [#61](https://github.com/megageek/nutripoints-homeassistant/issues/61)
* support recipe ingredient scale target events ([ca2ece1](https://github.com/megageek/nutripoints-homeassistant/commit/ca2ece170c72c6a75d327fdcb954dd51998e1a60)), closes [#62](https://github.com/megageek/nutripoints-homeassistant/issues/62)


### Bug Fixes

* handle timezone-naive weighing session expiry timestamps ([005ab26](https://github.com/megageek/nutripoints-homeassistant/commit/005ab26b2d11d27ac027354f19d18cd79a5a7ca0)), closes [#60](https://github.com/megageek/nutripoints-homeassistant/issues/60)

## [0.5.5](https://github.com/megageek/nutripoints-homeassistant/compare/v0.5.4...v0.5.5) (2026-12-06)


### Bug Fixes

* **api:** reconnect after a silent SSE stream ([3b1f6d4](https://github.com/megageek/nutripoints-homeassistant/commit/3b1f6d46782f35980f99bc744abad3a0e6965eca))
* **api:** recover from transient connection failures ([aeac8ec](https://github.com/megageek/nutripoints-homeassistant/commit/aeac8ec1f49857bad1f3c45ff2ec0335cd9bd298))

## [0.5.4](https://github.com/megageek/nutripoints-homeassistant/compare/v0.5.3...v0.5.4) (2026-09-14)


### Bug Fixes

* **api:** accept additive contract generations ([e858f47](https://github.com/megageek/nutripoints-homeassistant/commit/e858f47c80d4160f30a149494034ed131f521b8e))

## [0.5.3](https://github.com/megageek/nutripoints-homeassistant/compare/v0.5.2...v0.5.3) (2026-09-14)


### Bug Fixes

* **api:** support stable-rw-v15 contract ([f75356f](https://github.com/megageek/nutripoints-homeassistant/commit/f75356f446ccf4c7c0f901d339019babbb4db614))

## [0.5.2](https://github.com/megageek/nutripoints-homeassistant/compare/v0.5.1...v0.5.2) (2026-09-14)


### Bug Fixes

* **api:** support stable-rw-v14 contracts ([836ff92](https://github.com/megageek/nutripoints-homeassistant/commit/836ff9209adcac8569fd8902d7e83fd254ace75c))
* **core:** modernize Home Assistant API usage ([06e8817](https://github.com/megageek/nutripoints-homeassistant/commit/06e88170d6c9d9893b44a432e6bdceb50a002606))

## [0.5.1](https://github.com/megageek/nutripoints-homeassistant/compare/v0.5.0...v0.5.1) (2026-08-22)


### Bug Fixes

* **api:** support stable-rw-v12 contract ([7194145](https://github.com/megageek/nutripoints-homeassistant/commit/7194145f459a4af7020cb2089f25c746f17b248a))

## [0.5.0](https://github.com/megageek/nutripoints-homeassistant/compare/v0.4.0...v0.5.0) (2026-08-22)


### ⚠ BREAKING CHANGES

* **deps:** Nutri Points now requires Home Assistant 2026.8 or newer.

### Bug Fixes

* **deps:** require Home Assistant 2026.8 ([97178ed](https://github.com/megageek/nutripoints-homeassistant/commit/97178ed8ecdf8574c12ed4d00ee0d59ea125380b))
* **deps:** support stable-rw-v11 contract ([4acf465](https://github.com/megageek/nutripoints-homeassistant/commit/4acf4659cb580fd425055241daf85245c93acd7c)), closes [#25](https://github.com/megageek/nutripoints-homeassistant/issues/25)

## [0.4.0](https://github.com/megageek/nutripoints-homeassistant/compare/v0.3.5...v0.4.0) (2026-08-16)


### ⚠ BREAKING CHANGES

* **entity:** The Has planned food binary sensor and the planned_points, projected_remaining_points, detail_message, detail_error_code, and detail_retryable state attributes are removed.

### Features

* **api:** support stable-rw-v10 contract ([897b0f5](https://github.com/megageek/nutripoints-homeassistant/commit/897b0f5fd0e67eaac36b87050126b8a4866a70de)), closes [#23](https://github.com/megageek/nutripoints-homeassistant/issues/23)


### Bug Fixes

* **entity:** remove obsolete planning interface ([95165ca](https://github.com/megageek/nutripoints-homeassistant/commit/95165ca51d328242f912fb9e1f200b3e00f1595b))

## [0.3.5](https://github.com/megageek/nutripoints-homeassistant/compare/v0.3.4...v0.3.5) (2026-08-02)


### Features

* support recipe print request events and stable-rw-v9 ([71e7dec](https://github.com/megageek/nutripoints-homeassistant/commit/71e7deccba099cf3465a83711abe76be2ae48a43))
* **trigger:** support recipe print request events ([b6f97ea](https://github.com/megageek/nutripoints-homeassistant/commit/b6f97ea309eb9e1fb5b68eec77bba6229c452a52)), closes [#18](https://github.com/megageek/nutripoints-homeassistant/issues/18)


### Bug Fixes

* **repairs:** deduplicate contract mismatch issue ([53f5fac](https://github.com/megageek/nutripoints-homeassistant/commit/53f5facb2efcf9a166bdd24a951ac762f13d279a))

## [0.3.4](https://github.com/megageek/nutripoints-homeassistant/compare/v0.3.3...v0.3.4) (2026-07-30)


### Features

* **contract:** support stable-rw-v8 ([9d30db0](https://github.com/megageek/nutripoints-homeassistant/commit/9d30db05b40e26e50d4e82b30cc6cb7465933dab))
* **contract:** support stable-rw-v8 ([ba63242](https://github.com/megageek/nutripoints-homeassistant/commit/ba632421e21f3754e9ff9af40776cd3a1b9288e3))

## [0.3.3](https://github.com/megageek/nutripoints-homeassistant/compare/v0.3.2...v0.3.3) (2026-07-26)


### Bug Fixes

* **triggers:** support not-triggered reporter ([08c7a09](https://github.com/megageek/nutripoints-homeassistant/commit/08c7a09b000c5a07a65df7a0cbb26564594d753d))

## [0.3.2](https://github.com/megageek/nutripoints-homeassistant/compare/v0.3.1...v0.3.2) (2026-07-26)


### Bug Fixes

* **triggers:** add automation UI metadata ([f5fe5af](https://github.com/megageek/nutripoints-homeassistant/commit/f5fe5af13ed92d253ec5b846f93f0bc109710812))

## [0.3.1](https://github.com/megageek/nutripoints-homeassistant/compare/v0.3.0...v0.3.1) (2026-07-26)


### Features

* add food weighing sessions ([d426033](https://github.com/megageek/nutripoints-homeassistant/commit/d4260338b2c84bcfc38806545cf33150c6da404d)), closes [#4](https://github.com/megageek/nutripoints-homeassistant/issues/4)

## [0.3.0](https://github.com/megageek/nutripoints-homeassistant/compare/v0.2.0...v0.3.0) (2026-07-26)


### ⚠ BREAKING CHANGES

* default Nutri Points entity IDs are renamed with the server label during migration; manually customized entity IDs are preserved.

### Features

* **entity:** add device metadata and diagnostics ([140ff27](https://github.com/megageek/nutripoints-homeassistant/commit/140ff277eb0a938a0fbf8ba813f564e6f612ddd4))
* support persistent multi-server identity ([3fbc5f2](https://github.com/megageek/nutripoints-homeassistant/commit/3fbc5f237e31696ef73873646471510885d423fb))


### Bug Fixes

* **config:** harden entry lifecycle and reauthentication ([ae0065c](https://github.com/megageek/nutripoints-homeassistant/commit/ae0065c6690c7b5547693e0b3de58564a0e12a02))
* **tests:** restore reliable validation tooling ([7731a94](https://github.com/megageek/nutripoints-homeassistant/commit/7731a9434371cf646525e5f31f9fee70570bdac6))
