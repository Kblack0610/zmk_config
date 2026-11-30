# zmk_config

ZMK firmware config for a Corne with nice!view: `config/corne.keymap`, `config/corne.conf`, `build.yaml` (the build matrix) and `config/west.yml`. A push builds the firmware in GitHub Actions through the reusable zmk workflow.

## Checks

`ci/check.py` runs the offline checks: `build.yaml` and `west.yml` parse, the keymap has one 42-key layer per `L_*` index and uses no undefined layer name, and the hook and the CI `check` job both still run it. `.githooks/pre-push` runs it before every push, and CI runs it again as the authority (speed lever 3 of [ci.md](https://github.com/Kblack0610/.dotfiles/blob/main/.local/src/docs/ci.md)); the firmware build itself is CI only, since it needs the Zephyr toolchain. In a clone without the global hook dispatcher: `git config core.hooksPath .githooks`.
