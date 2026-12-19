# Manual sign-in

On some systems the Fusion sign-in window renders black or freezes,
even though the install itself is fine. This has been reported on
AMD RADV and Intel Arc, both under Wayland. The sign-in itself works —
only the embedded sign-in window (WebView2) fails to display.

You can bypass that window and sign in manually:

1. Click **Sign in** in Fusion and complete the sign-in in your browser.
   (One user reported that double-clicking the black window opened the
   browser.)
2. When the browser asks to open the link, copy the
   `adskidmgr:/login?code=...` URL instead of opening it.
   **Do not share this URL with anyone** — it contains a sign-in code.
3. If your browser does not let you copy that link, copy the callback
   URL from the address bar instead. It looks like
   `https://signin.autodesk.com/idmgr/callback#code=...&state=...`.
   Convert it by replacing everything up to the `#` with
   `adskidmgr:/login?`, giving `adskidmgr:/login?code=...&state=...`.
4. In a terminal, pass it to the handler script, keeping the quotes:

       ~/.local/share/applications/adskidmgr-handler.sh "adskidmgr:/login?code=..."

   Replace the `...` part with the full URL you copied.
5. Fusion should pick up the sign-in within a few seconds.

This is only needed when Fusion asks you to sign in. Normal launches while signed in are unaffected.

## Notes

- This is a workaround, not a fix: the sign-in window itself still
  renders black or freezes on the affected systems.
- `--disable-gpu` for the sign-in window
  (`WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS="--disable-gpu"`) was tested
  on both AMD RADV and Intel Arc and did not help, so it is not
  recommended as a fix.
- If manual sign-in does not work either, please open an issue with
  your GPU and driver, whether you are on Wayland or X11, and the
  output of `./diagnose.sh`.
