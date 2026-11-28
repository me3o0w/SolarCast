from base64 import b64encode
from pathlib import Path

import streamlit as st


PAGE_LOADING_CSS = """
.sc-page-loading {--sc-loader-line:light-dark(#25668e,#49baff);--sc-loader-fill:light-dark(#2c7fb5,#45c7ff);--sc-loader-glow:light-dark(#2c7fb54d,#34b9ff55);position:fixed;inset:0;z-index:10000002;display:grid;place-items:center;background:light-dark(#eaf2fa,#030326);color:light-dark(#1c567b,#70ccff);min-height:100dvh;padding:24px;}
.sc-page-loader-content {width:min(100%,360px);text-align:left;}
.sc-page-loader-icon {font-size:42px;line-height:1.4;margin-bottom:18px;color:var(--sc-loader-fill);animation:sc-page-float 2s ease-in-out infinite;}
.sc-page-loader-title {color:light-dark(#152c45,#e2f3ff);font-size:22px;font-weight:600;margin-bottom:28px;}
.sc-page-loader-label {font-size:18px;margin-bottom:5px;}
.sc-page-loader-bar {display:flex;gap:6px;border:2px solid var(--sc-loader-line);padding:3px;height:30px;box-shadow:0 0 0 2px var(--sc-loader-glow);}
.sc-page-loader-bar i {flex:1;min-width:0;background:var(--sc-loader-fill);opacity:.15;animation:sc-page-segment 1.5s ease-in-out infinite;animation-delay:calc(var(--segment) * .1s);}
.sc-page-loader-content p {color:light-dark(#486780,#8ba6c7);font-size:13px;margin-top:18px;line-height:1.6;}
.sc-page-archive .sc-page-loader-bar i {animation-direction:reverse;}
.sc-page-tuning .sc-page-loader-bar i {animation-delay:calc(var(--segment) * -.16s);}
.sc-page-power .sc-page-loader-bar i {transform-origin:bottom;animation-name:sc-page-power;}
.sc-page-terms .sc-page-loader-bar i {animation-delay:calc(var(--segment) * .08s);animation-duration:1.8s;}
.sc-page-about .sc-page-loader-bar i {animation-delay:calc(var(--segment) * -.12s);animation-duration:2s;}
@keyframes sc-page-segment {0%,100% {opacity:.15;} 45% {opacity:1;box-shadow:0 0 8px var(--sc-loader-glow);}}
@keyframes sc-page-power {0%,100% {opacity:.3;transform:scaleY(.3);} 50% {opacity:1;transform:scaleY(1);}}
@keyframes sc-page-float {50% {transform:translateY(-5px);}}
@media (prefers-reduced-motion:reduce) {
 .sc-page-loader-icon,.sc-page-loader-bar i {animation:none;}
 .sc-page-loader-bar i {opacity:.7;}
}
html:has(.sc-page-loading),body:has(.sc-page-loading) {overflow:hidden;overscroll-behavior:none;}
"""


def render_signup_welcome():
    logo = b64encode(Path(__file__).with_name("logo.png").read_bytes()).decode("ascii")
    markup = """
<style>
.stApp:has(.sc-signup-welcome) {
 background:
  radial-gradient(ellipse at 77% 75%, #3a2777 0, transparent 53%),
  radial-gradient(ellipse at 29% 68%, #183967 0, transparent 58%),
  linear-gradient(165deg, #070a14 0%, #0c1227 60%, #14102c 100%);
}
.stApp:has(.sc-signup-welcome) [data-testid="stHeader"],
.stApp:has(.sc-signup-welcome) [data-testid="stMain"] {background:transparent;}
.stApp:has(.sc-signup-welcome) [data-testid="stToolbar"] {visibility:hidden;}
.stMainBlockContainer:has(.sc-signup-welcome) {
 box-sizing:border-box;max-width:none;width:100%;padding:0;gap:0;
}
.stMainBlockContainer:has(.sc-signup-welcome) > [data-testid="stVerticalBlock"] {gap:0;}
.st-key-solar_signup_welcome {
 --sc-welcome-padding:clamp(1.25rem,5vw,3rem);
 box-sizing:border-box;min-height:100vh;min-height:100dvh;
 position:relative;padding:calc(var(--sc-welcome-padding) + 36px) var(--sc-welcome-padding);
}
.st-key-solar_signup_welcome [data-testid="stElementContainer"]:has(.sc-signup-welcome) {position:static;}
.sc-welcome-brand {
 position:absolute;top:var(--sc-welcome-padding);left:var(--sc-welcome-padding);
 display:flex;align-items:center;gap:.6rem;
 color:#f4f6ff;font-size:1.125rem;font-weight:700;letter-spacing:-.025em;
}
.sc-welcome-brand img {display:block;object-fit:contain;}
.sc-welcome-content {text-align:center;}
.sc-welcome-content h1 {
 margin:0;padding:0;color:#f4f6ff;font-size:clamp(2.3rem,7vw,4.5rem);
 font-weight:550;line-height:1.15;letter-spacing:.14em;text-transform:uppercase;
}
.sc-welcome-content p {
 margin:1.1rem auto .8rem;max-width:34ch;color:#d9e0f2;
 font-size:clamp(1rem,2.5vw,1.125rem);line-height:1.6;
}
.st-key-solar_signup_welcome [data-testid="stButton"] button {
 min-height:44px;padding:0 1.35rem;border:0;border-radius:999px;
 background:#f4f6ff;color:#10172c;font-weight:650;
}
.st-key-solar_signup_welcome [data-testid="stButton"] button:hover {background:#dde6ff;}
.st-key-solar_signup_welcome [data-testid="stButton"] button:focus-visible {
 outline:2px solid #a8c5ff;outline-offset:4px;
}
</style>
<section class="sc-signup-welcome" aria-labelledby="sc-welcome-title">
 <div class="sc-welcome-brand">
  <img src="data:image/png;base64,WELCOME_LOGO" width="36" height="36" alt="">SolarCast
 </div>
 <div class="sc-welcome-content">
  <h1 id="sc-welcome-title">Welcome</h1>
  <p>Your email is confirmed. You're signed in to SolarCast.</p>
 </div>
</section>
"""
    with st.container(key="solar_signup_welcome", horizontal_alignment="center", vertical_alignment="center"):
        st.html(markup.replace("WELCOME_LOGO", logo))
        return st.button("Continue to dashboard", key="solar_continue_to_dashboard")


def apply_auth_styles():
    background = b64encode(Path(__file__).with_name("login-background.png").read_bytes()).decode("ascii")
    st.html("""
<style>
.stApp:has(.st-key-solar_auth_panel) {
 background:#63b4f2 url("data:image/png;base64,LOGIN_BACKGROUND") center bottom / cover no-repeat;
}
.stApp:has(.st-key-solar_auth_panel) [data-testid="stHeader"] {background:transparent;}
.stMainBlockContainer:has(.st-key-solar_auth_panel) {
 box-sizing:border-box;width:100%;min-height:100vh;min-height:100dvh;
 height:auto;flex-shrink:0;padding:3rem 1rem;
 display:flex;align-items:center;justify-content:center;
}
.stMainBlockContainer:has(.st-key-solar_auth_panel) > [data-testid="stVerticalBlock"] {
 align-items:center;
}
.st-key-solar_auth_panel {
 box-sizing:border-box;padding:clamp(1.25rem,5vw,2rem);
 background:transparent;
 -webkit-backdrop-filter:blur(26px);
 backdrop-filter:blur(26px);
 border:1px solid rgba(236,250,255,.56);border-radius:32px;
 box-shadow:
  0 16px 44px rgba(12,52,94,.22),
  inset 1px 2px 3px rgba(255,255,255,.82),
  inset -1px -2px 4px rgba(249,254,255,.56),
  inset 0 -12px 28px rgba(54,122,176,.12);
}
.st-key-solar_auth_panel h1 {
 color:#0c223a;text-align:center;padding-top:0;
 font-size:clamp(2rem,7vw,2.65rem);letter-spacing:-.045em;
 background:linear-gradient(100deg,#0c223a 30%,#00453f 66%);
 background-clip:text;-webkit-background-clip:text;-webkit-text-fill-color:transparent;
}
/* A backdrop filter would contain the fixed overlay inside the glass panel. */
.st-key-solar_auth_panel:has(.sc-page-loading) {
 -webkit-backdrop-filter:none;backdrop-filter:none;
}
.st-key-solar_auth_panel [data-testid="stForm"] {
 background:transparent;border:0;padding:0;
}
.st-key-solar_auth_panel :is(h3,[data-testid="stText"],[data-testid="stCaptionContainer"],[data-testid="stWidgetLabel"] p) {
 color:#0c223a;
}
.st-key-solar_auth_panel [data-testid="stWidgetLabel"] p {
 font-weight:600;
}
.st-key-solar_auth_panel [data-testid="stTextInputRootElement"] {
 min-height:50px;border:1px solid #426487;border-radius:999px;
 background:rgba(6,22,45,.56);
 box-shadow:inset 0 1px 3px rgba(0,0,0,.24);
}
.st-key-solar_auth_panel [data-testid="stTextInputRootElement"]:focus-within {
 border-color:#34ddf3;box-shadow:0 0 0 2px rgba(45,223,245,.25);
}
.st-key-solar_auth_panel [data-testid="stTextInputRootElement"] button {
 background:transparent;
}
.st-key-solar_auth_panel input {color:#f2f9ff;}
.st-key-solar_auth_panel input::placeholder {color:#b7cce2;opacity:1;}
.st-key-solar_auth_panel [data-testid="stTextInput"] [data-testid="stIconMaterial"],
.st-key-solar_auth_panel [data-testid="stTextInputRootElement"] button {color:#3edff0;}
.st-key-solar_auth_panel .sc-auth-forgot {
 text-align:right;
}
.st-key-solar_auth_panel a.sc-auth-link {
 color:#0c223a;font-size:.875rem;font-weight:600;
 text-decoration:underline;text-underline-offset:.18em;
}
.st-key-solar_auth_panel a.sc-auth-link:focus-visible {
 outline:2px solid currentColor;outline-offset:3px;
}
.st-key-solar_auth_panel button[role="radio"][aria-checked="true"] {
 background:#103e55;border-color:#299bac;color:#69f1f1;
}
.st-key-solar_auth_panel [data-testid="stFormSubmitButton"] button {
 min-height:48px;border:0;border-radius:999px;
 background:linear-gradient(102deg,#24ccff,#24e7a7);color:#081b2c;font-weight:700;
}
.st-key-solar_auth_panel [data-testid="stFormSubmitButton"] button:hover {
 background:linear-gradient(102deg,#63e0ff,#61f3bf);
}
.st-key-solar_auth_panel [data-testid="stFormSubmitButton"] button:focus-visible {
 outline:2px solid #74f9fa;outline-offset:3px;
}
.st-key-solar_auth_panel [data-testid="stAlertContainer"] {
 background:#142438;
}
PAGE_LOADING_CSS
</style>
""".replace("LOGIN_BACKGROUND", background).replace("PAGE_LOADING_CSS", PAGE_LOADING_CSS))


def apply_styles():
    st.html(Path(__file__).with_name("sidebar.css"))
    asset = Path(__file__).with_name("solar-array.jpg")
    photo = b64encode(asset.read_bytes()).decode("ascii") if asset.is_file() else ""
    st.markdown("""
<style>
[data-testid="stHeader"] {height:2.5rem;background:light-dark(#f4f6fa,#0c1420);}
.stMainBlockContainer,.block-container {max-width:1220px;padding-top:2.75rem;padding-bottom:3rem;}
[data-testid="stMain"] .st-key-overview_actions {
 flex-direction:row !important;justify-content:flex-end;
}
.st-key-overview_actions [data-testid="stButton"] button {
 min-height:44px;font-size:1rem;
}
.st-key-overview_actions [data-testid="stButton"] button:focus-visible {
 outline:3px solid light-dark(#245c90,#edf2f7);outline-offset:3px;
}
.sc-hero {background-color:#172532;background-image:linear-gradient(90deg,#0a131ff7 0%,#0a131fe0 28%,#0a131f45 67%,#0a131f15 100%),url("data:image/jpeg;base64,PHOTO");background-size:cover;background-position:center 55%;border:1px solid #46515d;border-radius:13px;padding:32px 36px;min-height:305px;display:flex;flex-direction:column;justify-content:space-between;}
.sc-title {margin:0;font-size:clamp(24px,4vw,35px);line-height:1.12;letter-spacing:-.05em;color:#f4f6f8;}
.sc-hero time {display:table;margin-top:6px;padding:3px 8px;background:#0c1420;border-radius:4px;color:#d3dfeb;font-size:1rem;line-height:1.5;}
.sc-power-label {display:table;padding:3px 8px;background:#0c1420;border-radius:4px;font-size:1rem;line-height:1.5;font-weight:650;color:#edf2f7;}
.sc-number {font-size:clamp(46px,7vw,79px);letter-spacing:-.065em;line-height:1;font-weight:760;font-variant-numeric:tabular-nums;color:#fff;overflow-wrap:anywhere;}
.sc-status {display:inline-flex;align-items:center;gap:8px;margin-top:9px;padding:6px 10px;background:#0c1420;border:1px solid #7c684c;border-radius:6px;color:#ffd29a;font-size:1rem;line-height:1.5;font-weight:650;}
.sc-status-icon {width:22px;height:22px;flex:0 0 22px;}
.sc-readings {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin-top:12px;}
.sc-reading {background:light-dark(#fbfcff,#141f2e);border:1px solid light-dark(#cad4e2,#2d3c50);border-radius:9px;padding:15px 17px;display:flex;flex-direction:column;gap:5px;}
.sc-reading span {font-size:1rem;font-weight:600;line-height:1.5;}
.sc-reading strong {font-size:23px;font-variant-numeric:tabular-nums;}
.sc-reading-value {display:flex;align-items:center;gap:10px;}
.sc-weather-icon {display:block;width:38px;height:38px;flex:0 0 38px;color:light-dark(#965209,#ffbe6b);}
.sc-weather-cloud {fill:light-dark(#fbfcff,#141f2e);stroke:light-dark(#36526d,#d3dfeb);}
.sc-reading.sc-solar strong {color:light-dark(#875006,#ffbe6b);}
.sc-source {color:light-dark(#465b72,#bfcedd);margin:12px 0 3px;font-size:1rem;line-height:1.5;}

.sc-loading {--sc-cycle:12s;position:fixed;inset:0;margin:0;z-index:10000000;isolation:isolate;overflow:hidden;width:100vw;max-width:none;padding:0;height:100vh;height:100dvh;border:0;border-radius:0;background:radial-gradient(ellipse at 50% 76%,#17395655,transparent 53%),linear-gradient(#070c18 0%,#0b1733 48%,#102951 85%,#142d42);text-align:center;box-shadow:0 0 0 100vmax #080f1d;animation:sc-reveal .6s ease-out;}
.sc-loading > .sc-loading-village {position:absolute;inset:0;display:block;width:100%;height:100%;min-height:100%;margin:0;padding:0;border:0;background-size:100% 100%;background-position:center bottom;background-repeat:no-repeat;pointer-events:none;z-index:0;}
.sc-loading::before {content:"";position:absolute;inset:0;background:linear-gradient(#060b1866,transparent 55%,#060b181a);z-index:1;pointer-events:none;}
.sc-loading::after {content:"";position:absolute;inset:0;pointer-events:none;border-radius:inherit;box-shadow:inset 0 0 95px #02071166;z-index:4;}
.sc-loading-heading {position:absolute;top:8%;left:0;right:0;z-index:3;text-align:center;}
.sc-loading-brand {color:#f2f5f9;font-size:26px;font-weight:750;line-height:1.2;letter-spacing:-.06em;}
.sc-loading-brand > span {color:#ffcd87;}
.sc-loading-label {display:flex;align-items:center;justify-content:center;gap:9px;margin-top:14px;color:#edf2f7;font-size:12px;font-weight:500;letter-spacing:.18em;text-transform:uppercase;line-height:1.5;}
.sc-loading-dots {display:inline-flex;align-items:center;gap:4px;height:12px;}
.sc-loading-dots > i {width:4px;height:4px;border-radius:50%;background:#ffd494;opacity:.35;animation:sc-dots 1.65s ease-in-out infinite;}
.sc-loading-dots > i:nth-child(2) {animation-delay:.18s;}
.sc-loading-dots > i:nth-child(3) {animation-delay:.36s;}
.sc-loading-art {position:absolute;top:21%;left:50%;width:230px;height:230px;transform:translateX(-50%);z-index:2;}
.sc-sun {position:absolute;inset:10.4%;border-radius:50%;overflow:hidden;background:radial-gradient(circle at 39% 34%,#fff4ba 0%,#ffd075 39%,#ffac42 70%,#e87829 100%);box-shadow:inset -4px -5px 17px #b84d2440,0 0 3px 2px #ffe1a9aa,0 0 22px #ffbe6b66,0 0 65px #ffb95e38,0 0 120px #ffb95e16;animation:sc-breathe 6s ease-in-out infinite;}
.sc-sun-corona {position:absolute;inset:-15px;border-radius:50%;background:radial-gradient(circle,transparent 42%,#ffcd7421 49%,#ffb95e12 54%,transparent 69%);animation:sc-corona 6s ease-in-out infinite;}
.sc-sun-surface {position:absolute;inset:-35%;opacity:.5;background:radial-gradient(ellipse at 35% 25%,#fff6cf 0 9%,transparent 20%),radial-gradient(ellipse at 58% 65%,#d98a27 0 8%,transparent 21%),radial-gradient(ellipse at 25% 57%,#fff0a9 0 10%,transparent 21%),radial-gradient(ellipse at 74% 38%,#ffc064 0 12%,transparent 24%),radial-gradient(ellipse at 51% 41%,#ffedb1 0 8%,transparent 19%);filter:blur(6px);animation:sc-solar-turn 80s linear infinite;}
.sc-sun-grain {position:absolute;inset:0;opacity:.19;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='180' height='180'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.18' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)' opacity='.8'/%3E%3C/svg%3E");mix-blend-mode:soft-light;}
.sc-sun-rays {position:absolute;inset:0;animation:sc-solar-turn 60s linear infinite;filter:drop-shadow(0 0 6px #ffbd6366);}
.sc-sun-rays > i {position:absolute;inset:0;transform:rotate(var(--ray-angle));}
.sc-sun-rays > i::before {content:"";position:absolute;left:46%;top:-9%;width:8%;height:23%;background:linear-gradient(#ffe9a9,#ffb955);clip-path:polygon(50% 0,100% 100%,0 100%);}
.sc-sun-rays > i:nth-child(even)::before {top:-5%;height:19%;background:linear-gradient(#ffdc8c,#f69b3d);}

.sc-loading-copy {position:fixed;top:63vh;top:63dvh;left:50%;transform:translateX(-50%);z-index:10000001;width:max-content;padding:0;border:0;background:none;box-shadow:none;text-align:center;pointer-events:none;text-shadow:0 2px 14px #07172e;}
.sc-loading-count {color:#f6e4cf;font-size:23px;font-weight:400;font-variant-numeric:tabular-nums;letter-spacing:.01em;line-height:1.2;}
.sc-loading-count > span {font-size:17px;margin-left:2px;color:#d7c4ac;}
.sc-loading-note {position:absolute;bottom:17px;left:15px;right:15px;z-index:3;color:#9bafc6;font-size:8px;letter-spacing:.17em;}
.sc-village-day {opacity:0;animation:sc-daylight var(--sc-cycle) cubic-bezier(.4,0,.2,1) both;}
.sc-daybreak {position:absolute;inset:0;z-index:1;pointer-events:none;opacity:0;background:radial-gradient(ellipse at 50% 85%,#ffc07466,transparent 65%),linear-gradient(transparent 30%,#ffad7238);mix-blend-mode:screen;animation:sc-dawn var(--sc-cycle) ease-in-out both;}
.sc-solar-journey {position:absolute;inset:0;opacity:0;animation:sc-solar-journey var(--sc-cycle) cubic-bezier(.4,0,.2,1) both;}
.sc-loading-heading {text-shadow:0 2px 18px #07172e88;}
.sc-loading-note {padding-bottom:env(safe-area-inset-bottom);text-shadow:0 1px 8px #07172e;color:#e1eaf3;}
@keyframes sc-daylight {0%,8% {opacity:0;}32%,64% {opacity:1;}94%,100% {opacity:0;}}
@keyframes sc-solar-visibility {0%,8% {opacity:0;}32%,64% {opacity:1;}94%,100% {opacity:0;}}
@keyframes sc-dawn {0%,8%,40%,55%,90%,100% {opacity:0;}24%,73% {opacity:.8;}}
@keyframes sc-solar-journey {
 0%,8% {opacity:0;transform:translate3d(24vw,32vh,0) scale(.65);}
 25% {opacity:1;transform:translate3d(8vw,7vh,0) scale(.9);}
 40%,54% {opacity:1;transform:translate3d(0,0,0) scale(1);}
 73% {opacity:.85;transform:translate3d(-14vw,18vh,0) scale(.85);}
 88%,100% {opacity:0;transform:translate3d(-24vw,36vh,0) scale(.6);}
}
@keyframes sc-solar-journey-mobile {
 0%,8% {opacity:0;transform:translate3d(18vw,24vh,0) scale(.65);}
 25% {opacity:1;transform:translate3d(7vw,5vh,0) scale(.9);}
 40%,54% {opacity:1;transform:translate3d(0,0,0) scale(1);}
 73% {opacity:.8;transform:translate3d(-10vw,10vh,0) scale(.85);}
 88%,100% {opacity:0;transform:translate3d(-18vw,24vh,0) scale(.6);}
}
@media (max-width:700px) and (prefers-reduced-motion:no-preference) {
 .sc-solar-journey {animation-name:sc-solar-journey-mobile;}
}
@keyframes sc-solar-turn {to {transform:rotate(360deg);}}
@keyframes sc-breathe {50% {transform:scale(1.025);}}
@keyframes sc-corona {50% {transform:scale(1.07);opacity:.65;}}
@keyframes sc-dots {0%,70%,100% {opacity:.3;transform:scale(.8);}35% {opacity:1;transform:scale(1.15);}}
@keyframes sc-reveal {from {opacity:0;}to {opacity:1;}}
@media (prefers-reduced-motion:reduce) {
 .sc-solar-journey,.sc-loading,.sc-sun,.sc-sun-corona,.sc-sun-rays,.sc-sun-surface,.sc-loading-dots > i {animation:none;}
 .sc-solar-journey {animation:sc-solar-visibility var(--sc-cycle) ease-in-out both;}
 /* Keep the gentle background crossfade; only remove spatial movement. */
}
[data-testid="stMain"] [data-testid="stButton"] button {background:#ffb95e;color:#181e28;border:1px solid #ffb95e;border-radius:7px;font-weight:650;}
[data-testid="stMain"] [data-testid="stButton"] button:hover {background:#ffd097;color:#181e28;}
@media (max-width: 700px) {
 .sc-loading {position:fixed;inset:0;width:100vw;max-width:none;height:100vh;height:100dvh;margin:0;border:0;border-radius:0;touch-action:none;overscroll-behavior:none;}
 .sc-loading-heading {top:max(7vh,calc(env(safe-area-inset-top,0px) + 16px));top:max(7dvh,calc(env(safe-area-inset-top,0px) + 16px));padding:0 max(16px,env(safe-area-inset-right,0px)) 0 max(16px,env(safe-area-inset-left,0px));}
 .sc-loading-brand {font-size:clamp(22px,7vw,28px);}
 .sc-loading-label {font-size:11px;margin-top:10px;gap:8px;}
 .sc-loading-art {--sc-sun-size:clamp(116px,min(46vw,27vh),210px);--sc-sun-size:clamp(116px,min(46vw,27dvh),210px);top:calc(42% - var(--sc-sun-size) / 2);width:var(--sc-sun-size);height:var(--sc-sun-size);}
 .sc-loading > .sc-loading-village {background-size:cover;background-position:74% bottom;}
 .sc-loading-copy {top:66vh;top:66dvh;max-width:calc(100vw - 32px);}
 .sc-loading-count {font-size:clamp(20px,6vw,25px);}
 .sc-loading-count > span {font-size:15px;}
 .sc-loading-note {bottom:max(16px,env(safe-area-inset-bottom,0px));padding:0;left:max(16px,env(safe-area-inset-left,0px));right:max(16px,env(safe-area-inset-right,0px));font-size:8px;letter-spacing:.1em;line-height:1.5;}
 .sc-sun-surface {filter:blur(4px);}
 .stMainBlockContainer,.block-container {
  box-sizing:border-box;width:100%;padding:3rem 1rem 2rem;
 }
 .sc-hero {
  min-height:265px;padding:20px;background-position:62% center;
  background-image:linear-gradient(90deg,#0a131ff5,#0a131f78),url("data:image/jpeg;base64,PHOTO");
 }
 .sc-title {font-size:clamp(24px,7vw,32px);}
 .sc-number {font-size:clamp(44px,14vw,64px);}
 .sc-readings {grid-template-columns:minmax(0,1fr);gap:8px;}
 .sc-reading {flex-direction:row;justify-content:space-between;align-items:center;gap:12px;}
 .sc-reading strong {font-size:19px;white-space:nowrap;}
 .sc-source {font-size:1rem;line-height:1.5;}
 [data-testid="stMain"] [data-testid="stHorizontalBlock"] {
  flex-direction:column;gap:0.75rem;
 }
 [data-testid="stMain"] [data-testid="stHorizontalBlock"] > :is([data-testid="stColumn"],[data-testid="column"]) {
  flex:0 0 auto;width:100%;min-width:0;
 }
 [data-testid="stMain"] [data-testid="stButton"] button,
 [data-testid="stMain"] [data-testid="stNumberInput"] input {
  min-height:44px;
 }
}
/* Landscape phones and short windows share one compact, non-overlapping layout. */
@media (max-height:540px) {
 .sc-loading-heading {top:max(12px,env(safe-area-inset-top,0px));}
 .sc-loading-brand {font-size:20px;}
 .sc-loading-label {margin-top:6px;font-size:10px;}
 .sc-loading-art {--sc-sun-size:clamp(76px,28vh,145px);--sc-sun-size:clamp(76px,28dvh,145px);top:27%;width:var(--sc-sun-size);height:var(--sc-sun-size);}
 .sc-loading-copy {top:auto;bottom:max(7vh,calc(env(safe-area-inset-bottom,0px) + 10px));bottom:max(7dvh,calc(env(safe-area-inset-bottom,0px) + 10px));padding:0;}
 .sc-loading-count {font-size:19px;}
 .sc-loading-count > span {font-size:13px;}
 .sc-loading-note {display:none;}
 .sc-loading > .sc-loading-village {background-size:cover;background-position:center bottom;}
}
PAGE_LOADING_CSS
html:has(.sc-loading),body:has(.sc-loading) {overflow:hidden;overscroll-behavior:none;}
</style>
""".replace("PHOTO", photo).replace("PAGE_LOADING_CSS", PAGE_LOADING_CSS), unsafe_allow_html=True)
