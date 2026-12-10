# App icon source

`icon-1024.png` is the Clodia Personal badge, drawn by `web/brand/make-logo.py`
together with the web UI's brand master. To regenerate the icon set:

```sh
python3 web/brand/make-logo.py
(cd app && npx tauri icon src-tauri/icons/src/icon-1024.png -o /tmp/iconset)
# copy 32x32.png, 128x128.png, 128x128@2x.png, icon.icns, icon.ico, icon.png
```
