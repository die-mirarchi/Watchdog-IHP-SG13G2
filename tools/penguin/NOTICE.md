# KLayout Penguin para IHP SG13G2: aviso de modificación

Esta carpeta es una versión modificada de [KLayout Penguin](https://github.com/PenguinEino/klayout-penguin), hecha el
29/12/2026 para el repositorio Watchdog-IHP-SG13G2. No es la versión oficial ni tiene su respaldo; los errores de acá no
se informan allá. Licencia: GPL-3.0-or-later ([LICENSE](LICENSE)), igual que el original.

- **Nuevo:** `python/penguin/{sg13g2,schematic_sg13g2,explain_sg13g2}.py`, `decks.py`, `klayout`, `native/compilar.sh`, `tests/`.
- **Adaptado:** el parche de `native/` lleva los cambios de Penguin (hechos sobre KLayout 0.30.13) a KLayout 0.30.11, y los
  demás módulos de `python/penguin/` y `xschem/` aceptan un segundo proceso además de TR-1um.
- **Quitado:** la guía, los ejemplos, las pruebas y los instaladores del original.
- Los códigos y las condiciones de las reglas siguen los decks del IHP Open PDK (Apache-2.0); los valores se leen del PDK.

El aviso del original sigue sin cambios:

---

# ライセンスと、使う前に知っておくこと

## 元の KLayout を変えた版です

KLayout Penguin は、[KLayout](https://www.klayout.de/) 0.30.13 を元に、2026 年 12 月 19 日から変更を加えた版です。元の KLayout の作者は Matthias Köfferlein です。変えた所は、KLayout の `v0.30.13` との差分で全部見られます。

```sh
git diff 06b8ff4909ad1696c06c634183d8fd0eaa8a1b83 HEAD
```

## 公式の物ではありません

個人が作っている非公式の版です。KLayout、KiCad、OpenSUSI、東海理化などのプロジェクトや会社とは関係がなく、承認も受けていません。製品名は、それぞれの持ち主の商標または登録商標です。

不具合は、KLayout ではなく[このリポジトリの Issue](https://github.com/PenguinEino/klayout-penguin/issues) に知らせてください。

## ライセンス

全体は、GNU General Public License の 3 版か、それより後の版（GPL-3.0-or-later）です。全文は [LICENSE](LICENSE) にあります。

- 使う、直す、配るのは自由です。直した物やバイナリを配るときは、同じライセンスで、対応するソースも渡してください。
- ファイルの先頭に別の表示があれば、そのファイルだけを使うときはその表示に従えます。たとえば KLayout のファイルは、GPL の 2 版か、それより後の版です。
- ほかの人が作った物の一覧は [THIRD_PARTY.md](THIRD_PARTY.md) にあります。

## 保証はありません

このソフトウェアは、役に立つことを願って配っていますが、**何の保証もありません**。商品になるか、特定の目的に合うかも保証しません。詳しくは [LICENSE](LICENSE) の 15 条と 16 条を読んでください。

画面に出る DRC と LVS の表示は、作図の手助けです。製造に出す前には、必ず PDK の公式の手順で確かめてください。
