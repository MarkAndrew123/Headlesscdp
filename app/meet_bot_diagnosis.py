"""
Google Meet Bot Detection Diagnostic Script
============================================
Runs a full join attempt with:
  - Comprehensive fingerprint spoofing
  - System-level signal logging
  - Network request interception (CreateMeetingDevice RPC)
  - reCAPTCHA token capture
  - Detailed rejection reason reporting

Usage:
  python meet_bot_diagnostic.py --meet-link https://meet.google.com/xxx-xxxx-xxx
  python meet_bot_diagnostic.py --meet-link https://meet.google.com/xxx-xxxx-xxx --proxy-host 1.2.3.4 --proxy-port 5000 --proxy-user user --proxy-pass pass
"""

import time
import os
import sys
import json
import argparse
import logging
import random
import subprocess
from datetime import datetime

import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException

# ─── Logging Setup ────────────────────────────────────────────────────────────
os.makedirs("/tmp/meet_diag", exist_ok=True)
log_path = f"/tmp/meet_diag/diagnostic_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(log_path),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("MeetDiag")

# ─── Fingerprint Spoofing Scripts ─────────────────────────────────────────────

SPOOF_WEBGL = """
(function() {
    const getParameterProxy = new Proxy(WebGLRenderingContext.prototype.getParameter, {
        apply: function(target, ctx, args) {
            const param = args[0];
            if (param === 37445) return 'Intel Inc.';
            if (param === 37446) return 'Intel(R) Iris(TM) Plus Graphics 640';
            return Reflect.apply(target, ctx, args);
        }
    });
    WebGLRenderingContext.prototype.getParameter = getParameterProxy;

    // Also spoof WebGL2
    if (window.WebGL2RenderingContext) {
        const getParameterProxy2 = new Proxy(WebGL2RenderingContext.prototype.getParameter, {
            apply: function(target, ctx, args) {
                const param = args[0];
                if (param === 37445) return 'Intel Inc.';
                if (param === 37446) return 'Intel(R) Iris(TM) Plus Graphics 640';
                return Reflect.apply(target, ctx, args);
            }
        });
        WebGL2RenderingContext.prototype.getParameter = getParameterProxy2;
    }

    // Spoof getShaderPrecisionFormat to match real Intel GPU
    const origGetShaderPrecision = WebGLRenderingContext.prototype.getShaderPrecisionFormat;
    WebGLRenderingContext.prototype.getShaderPrecisionFormat = function(shaderType, precisionType) {
        const result = origGetShaderPrecision.apply(this, arguments);
        return result;
    };

    console.log('[DIAG] WebGL spoofing applied - vendor: Intel Inc., renderer: Intel Iris Plus 640');
})();
"""

SPOOF_CANVAS = """
(function() {
    const noise = () => (Math.random() - 0.5) * 0.01;

    const origToDataURL = HTMLCanvasElement.prototype.toDataURL;
    HTMLCanvasElement.prototype.toDataURL = function(type, quality) {
        const ctx = this.getContext('2d');
        if (ctx) {
            const imageData = ctx.getImageData(0, 0, this.width || 1, this.height || 1);
            for (let i = 0; i < imageData.data.length; i += 4) {
                imageData.data[i]     = Math.min(255, imageData.data[i]     + noise());
                imageData.data[i + 1] = Math.min(255, imageData.data[i + 1] + noise());
                imageData.data[i + 2] = Math.min(255, imageData.data[i + 2] + noise());
            }
            ctx.putImageData(imageData, 0, 0);
        }
        return origToDataURL.apply(this, arguments);
    };

    const origGetImageData = CanvasRenderingContext2D.prototype.getImageData;
    CanvasRenderingContext2D.prototype.getImageData = function(sx, sy, sw, sh) {
        const imageData = origGetImageData.apply(this, arguments);
        for (let i = 0; i < imageData.data.length; i += 4) {
            imageData.data[i]     += Math.floor(noise());
            imageData.data[i + 1] += Math.floor(noise());
        }
        return imageData;
    };

    console.log('[DIAG] Canvas fingerprint spoofing applied');
})();
"""

SPOOF_AUDIO = """
(function() {
    const origGetChannelData = AudioBuffer.prototype.getChannelData;
    AudioBuffer.prototype.getChannelData = function() {
        const array = origGetChannelData.apply(this, arguments);
        for (let i = 0; i < array.length; i += 100) {
            array[i] += (Math.random() - 0.5) * 0.0001;
        }
        return array;
    };

    const origCreateAnalyser = AudioContext.prototype.createAnalyser;
    AudioContext.prototype.createAnalyser = function() {
        const analyser = origCreateAnalyser.apply(this, arguments);
        const origGetFloatFrequencyData = analyser.getFloatFrequencyData.bind(analyser);
        analyser.getFloatFrequencyData = function(array) {
            origGetFloatFrequencyData(array);
            for (let i = 0; i < array.length; i++) {
                array[i] += (Math.random() - 0.5) * 0.1;
            }
        };
        return analyser;
    };

    console.log('[DIAG] Audio fingerprint spoofing applied');
})();
"""

SPOOF_NAVIGATOR = """
(function() {
    // Spoof hardware concurrency (real laptops show 4-16)
    Object.defineProperty(navigator, 'hardwareConcurrency', {
        get: () => 8
    });

    // Spoof device memory (real laptops show 4-16 GB)
    Object.defineProperty(navigator, 'deviceMemory', {
        get: () => 8
    });

    // Spoof platform
    Object.defineProperty(navigator, 'platform', {
        get: () => 'Win32'
    });

    // Spoof plugins (headless Chrome has 0 plugins — dead giveaway)
    const pluginData = [
        { name: 'Chrome PDF Plugin', filename: 'internal-pdf-viewer', description: 'Portable Document Format' },
        { name: 'Chrome PDF Viewer', filename: 'mhjfbmdgcfjbbpaeojofohoefgiehjai', description: '' },
        { name: 'Native Client', filename: 'internal-nacl-plugin', description: '' },
    ];
    Object.defineProperty(navigator, 'plugins', {
        get: () => {
            const arr = pluginData.map(p => {
                const plugin = Object.create(Plugin.prototype);
                Object.defineProperty(plugin, 'name', { get: () => p.name });
                Object.defineProperty(plugin, 'filename', { get: () => p.filename });
                Object.defineProperty(plugin, 'description', { get: () => p.description });
                return plugin;
            });
            arr.__proto__ = PluginArray.prototype;
            return arr;
        }
    });

    // Spoof languages
    Object.defineProperty(navigator, 'languages', {
        get: () => ['en-US', 'en']
    });

    console.log('[DIAG] Navigator spoofing applied - hardwareConcurrency:8, deviceMemory:8, platform:Win32, plugins:3');
})();
"""

SPOOF_SCREEN = """
(function() {
    Object.defineProperty(screen, 'colorDepth', { get: () => 24 });
    Object.defineProperty(screen, 'pixelDepth', { get: () => 24 });

    console.log('[DIAG] Screen spoofing applied');
})();
"""

# Intercept the critical CreateMeetingDevice RPC call and log everything
INTERCEPT_NETWORK = """
(function() {
    const origFetch = window.fetch;
    window.fetch = async function(...args) {
        const url = args[0];
        const options = args[1] || {};

        if (typeof url === 'string' && url.includes('CreateMeetingDevice')) {
            console.log('[DIAG][NETWORK] >>> CreateMeetingDevice REQUEST intercepted');
            console.log('[DIAG][NETWORK] URL:', url);
            console.log('[DIAG][NETWORK] Method:', options.method || 'GET');
            if (options.headers) {
                console.log('[DIAG][NETWORK] Headers:', JSON.stringify(options.headers));
            }
        }

        try {
            const response = await origFetch.apply(this, args);
            
            if (typeof url === 'string' && url.includes('CreateMeetingDevice')) {
                console.log('[DIAG][NETWORK] <<< CreateMeetingDevice RESPONSE status:', response.status);
                // Clone so we can read body without consuming it
                const clone = response.clone();
                clone.text().then(body => {
                    console.log('[DIAG][NETWORK] <<< CreateMeetingDevice RESPONSE body (first 500 chars):', body.substring(0, 500));
                }).catch(() => {});
            }
            
            return response;
        } catch (err) {
            if (typeof url === 'string' && url.includes('CreateMeetingDevice')) {
                console.log('[DIAG][NETWORK] <<< CreateMeetingDevice FETCH ERROR:', err.message);
            }
            throw err;
        }
    };

    // Also intercept XHR
    const origOpen = XMLHttpRequest.prototype.open;
    const origSend = XMLHttpRequest.prototype.send;
    
    XMLHttpRequest.prototype.open = function(method, url, ...rest) {
        this._diagUrl = url;
        this._diagMethod = method;
        return origOpen.apply(this, [method, url, ...rest]);
    };
    
    XMLHttpRequest.prototype.send = function(body) {
        const xhr = this;
        if (xhr._diagUrl && xhr._diagUrl.includes('CreateMeetingDevice')) {
            console.log('[DIAG][XHR] >>> CreateMeetingDevice XHR intercepted:', xhr._diagMethod, xhr._diagUrl);
        }
        xhr.addEventListener('load', function() {
            if (xhr._diagUrl && xhr._diagUrl.includes('CreateMeetingDevice')) {
                console.log('[DIAG][XHR] <<< CreateMeetingDevice XHR response status:', xhr.status);
                console.log('[DIAG][XHR] <<< CreateMeetingDevice XHR response (first 500 chars):', xhr.responseText.substring(0, 500));
            }
        });
        return origSend.apply(this, arguments);
    };

    console.log('[DIAG] Network interception for CreateMeetingDevice applied');
})();
"""

# Log all reCAPTCHA Enterprise calls
INTERCEPT_RECAPTCHA = """
(function() {
    // Watch for grecaptcha being loaded
    let recaptchaCheckInterval = setInterval(() => {
        if (window.grecaptcha && window.grecaptcha.enterprise) {
            clearInterval(recaptchaCheckInterval);
            console.log('[DIAG][RECAPTCHA] grecaptcha.enterprise is available');

            const origExecute = window.grecaptcha.enterprise.execute;
            window.grecaptcha.enterprise.execute = function(...args) {
                console.log('[DIAG][RECAPTCHA] execute() called with siteKey:', args[0]);
                console.log('[DIAG][RECAPTCHA] execute() action:', args[1] ? JSON.stringify(args[1]) : 'none');
                const result = origExecute.apply(this, args);
                if (result && result.then) {
                    result.then(token => {
                        console.log('[DIAG][RECAPTCHA] Token generated (first 50 chars):', token ? token.substring(0, 50) : 'NULL TOKEN');
                        if (!token) {
                            console.log('[DIAG][RECAPTCHA] *** NULL TOKEN - This is why CreateMeetingDevice returns 403 ***');
                        }
                    }).catch(err => {
                        console.log('[DIAG][RECAPTCHA] Token generation FAILED:', err.message);
                    });
                }
                return result;
            };
        }
    }, 500);

    console.log('[DIAG] reCAPTCHA Enterprise interception watchdog started');
})();
"""

# Log WebRTC fingerprint
LOG_WEBRTC = """
(function() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) {
        console.log('[DIAG][WEBRTC] enumerateDevices not available');
        return;
    }
    navigator.mediaDevices.enumerateDevices().then(devices => {
        console.log('[DIAG][WEBRTC] Total devices:', devices.length);
        devices.forEach((d, i) => {
            console.log('[DIAG][WEBRTC] Device', i, '- kind:', d.kind, 'label:', d.label || '(no label - permissions not granted)');
        });
        const hasCamera = devices.some(d => d.kind === 'videoinput');
        const hasMic = devices.some(d => d.kind === 'audioinput');
        console.log('[DIAG][WEBRTC] Has camera:', hasCamera, '| Has mic:', hasMic);
        if (!hasCamera || !hasMic) {
            console.log('[DIAG][WEBRTC] *** MISSING MEDIA DEVICES - This will cause getUserMedia to fail ***');
        }
    }).catch(err => {
        console.log('[DIAG][WEBRTC] enumerateDevices error:', err.message);
    });
})();
"""


def log_system_info():
    """Log system-level information that Google can fingerprint."""
    logger.info("=" * 60)
    logger.info("SYSTEM DIAGNOSTICS")
    logger.info("=" * 60)

    # CPU info
    try:
        cpu_info = subprocess.run(['nproc'], capture_output=True, text=True).stdout.strip()
        logger.info(f"CPU cores: {cpu_info}")
    except:
        logger.info("CPU cores: unknown")

    # Memory
    try:
        mem_info = subprocess.run(['free', '-h'], capture_output=True, text=True).stdout
        logger.info(f"Memory:\n{mem_info}")
    except:
        pass

    # Check for GPU
    try:
        gpu_info = subprocess.run(['lspci'], capture_output=True, text=True).stdout
        if 'VGA' in gpu_info or 'Display' in gpu_info or '3D' in gpu_info:
            logger.info(f"GPU detected: YES")
            for line in gpu_info.split('\n'):
                if any(x in line for x in ['VGA', 'Display', '3D']):
                    logger.info(f"  GPU: {line}")
        else:
            logger.warning("GPU detected: NO - running software rendering only")
    except:
        logger.warning("Could not check GPU")

    # Check display
    display = os.environ.get('DISPLAY', 'NOT SET')
    logger.info(f"DISPLAY env var: {display}")

    # Check PulseAudio
    try:
        pulse = subprocess.run(['pactl', 'info'], capture_output=True, text=True)
        if pulse.returncode == 0:
            logger.info("PulseAudio: RUNNING")
        else:
            logger.warning("PulseAudio: NOT RUNNING")
    except:
        logger.warning("PulseAudio: cannot check")

    # Public IP
    try:
        import urllib.request
        ip = urllib.request.urlopen('https://api.ipify.org', timeout=5).read().decode()
        logger.info(f"Public IP: {ip}")
    except:
        logger.warning("Could not determine public IP")

    logger.info("=" * 60)


def capture_and_log_browser_console(driver, phase_name):
    """Capture all browser console logs and categorize them."""
    logger.info(f"\n{'─'*40}")
    logger.info(f"BROWSER CONSOLE LOGS — Phase: {phase_name}")
    logger.info(f"{'─'*40}")

    try:
        logs = driver.get_log('browser')
        if not logs:
            logger.info("  (no console logs)")
            return

        diag_logs = []
        error_logs = []
        warning_logs = []
        other_logs = []

        for entry in logs:
            msg = entry.get('message', '')
            level = entry.get('level', '')

            if '[DIAG]' in msg:
                diag_logs.append(msg)
            elif level == 'SEVERE':
                error_logs.append(msg)
            elif level == 'WARNING':
                warning_logs.append(msg)
            else:
                other_logs.append(msg)

        if diag_logs:
            logger.info(f"\n  [DIAGNOSTIC SIGNALS] ({len(diag_logs)} entries):")
            for log in diag_logs:
                # Clean up the log message
                clean = log.replace('console-api ', '').strip()
                logger.info(f"    {clean}")

        if error_logs:
            logger.info(f"\n  [BROWSER ERRORS] ({len(error_logs)} entries):")
            for log in error_logs:
                logger.error(f"    {log[:300]}")

        if warning_logs:
            logger.info(f"\n  [BROWSER WARNINGS] ({len(warning_logs)} entries):")
            for log in warning_logs:
                logger.warning(f"    {log[:200]}")

    except Exception as e:
        logger.error(f"Failed to capture console logs: {e}")


def inject_all_spoofing(driver):
    """Inject all spoofing scripts via CDP before any navigation."""
    logger.info("Injecting fingerprint spoofing scripts...")

    scripts = {
        "WebGL": SPOOF_WEBGL,
        "Canvas": SPOOF_CANVAS,
        "Audio": SPOOF_AUDIO,
        "Navigator": SPOOF_NAVIGATOR,
        "Screen": SPOOF_SCREEN,
        "Network interceptor": INTERCEPT_NETWORK,
        "reCAPTCHA interceptor": INTERCEPT_RECAPTCHA,
    }

    for name, script in scripts.items():
        try:
            driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
                'source': script
            })
            logger.info(f"  ✓ {name} spoofing injected")
        except Exception as e:
            logger.error(f"  ✗ {name} spoofing FAILED: {e}")


def check_join_result(driver, wait):
    """
    Check the page state to determine exactly why the bot was rejected.
    Returns a detailed result dict.
    """
    result = {
        "status": "unknown",
        "reason": None,
        "indicators": []
    }

    # Check for hard rejection
    rejection_xpaths = [
        ("cant_join_message", "//*[contains(text(), \"You can't join this video call\")]"),
        ("not_allowed", "//*[contains(text(), 'not allowed')]"),
        ("blocked", "//*[contains(text(), 'blocked')]"),
        ("invalid_link", "//*[contains(text(), 'invalid') and contains(text(), 'link')]"),
    ]

    for indicator_name, xpath in rejection_xpaths:
        try:
            el = driver.find_element(By.XPATH, xpath)
            if el.is_displayed():
                result["status"] = "rejected_hard"
                result["reason"] = indicator_name
                result["indicators"].append(f"Found: {indicator_name} — text: '{el.text}'")
                logger.error(f"  ✗ HARD REJECTION: {indicator_name} — '{el.text}'")
        except NoSuchElementException:
            pass

    # Check for lobby/waiting room
    lobby_xpaths = [
        ("asking_to_join", "//*[contains(text(), 'Ask to join') or contains(text(), 'asking to join')]"),
        ("waiting_for_admit", "//*[contains(text(), 'waiting') or contains(text(), 'admit')]"),
    ]

    for indicator_name, xpath in lobby_xpaths:
        try:
            el = driver.find_element(By.XPATH, xpath)
            if el.is_displayed():
                result["status"] = "in_lobby"
                result["reason"] = indicator_name
                result["indicators"].append(f"In lobby: {indicator_name}")
                logger.info(f"  ✓ IN LOBBY: {indicator_name}")
        except NoSuchElementException:
            pass

    # Check for successful join
    success_xpaths = [
        ("leave_button", "//button[@aria-label='Leave call']"),
        ("meeting_controls", "//div[@data-call-ended='false']"),
        ("mute_button", "//button[@aria-label='Turn off microphone']"),
    ]

    for indicator_name, xpath in success_xpaths:
        try:
            el = driver.find_element(By.XPATH, xpath)
            if el.is_displayed():
                result["status"] = "joined"
                result["reason"] = indicator_name
                result["indicators"].append(f"Joined: {indicator_name}")
                logger.info(f"  ✓ SUCCESSFULLY JOINED: {indicator_name}")
        except NoSuchElementException:
            pass

    # Check current URL for clues
    try:
        current_url = driver.current_url
        result["current_url"] = current_url
        logger.info(f"  Current URL: {current_url}")
    except:
        pass

    # Check page title
    try:
        title = driver.title
        result["page_title"] = title
        logger.info(f"  Page title: {title}")
    except:
        pass

    return result


def run_diagnostic(meet_link, proxy_host=None, proxy_port=None, proxy_user=None, proxy_pass=None):
    log_system_info()

    logger.info("\n" + "=" * 60)
    logger.info("STARTING GOOGLE MEET BOT DETECTION DIAGNOSTIC")
    logger.info(f"Target: {meet_link}")
    logger.info(f"Proxy: {'YES - ' + proxy_host + ':' + str(proxy_port) if proxy_host else 'NO PROXY (direct Azure IP)'}")
    logger.info("=" * 60 + "\n")

    # ── Chrome Options ──────────────────────────────────────────
    options = uc.ChromeOptions()

    # Only clean, necessary flags — no bot-revealing flags
    flags = [
        '--no-sandbox',
        '--disable-setuid-sandbox',
        '--disable-dev-shm-usage',
        '--disable-features=IsolateOrigins,site-per-process',
        '--use-fake-ui-for-media-stream',
        '--use-fake-device-for-media-stream',
        '--autoplay-policy=no-user-gesture-required',
        '--enable-unsafe-swiftshader',   # Still needed for WebGL to work at all
        '--window-size=1920,1080',
        '--start-maximized',
        '--disable-notifications',
        '--disable-popup-blocking',
        '--disable-gpu',
        '--lang=en-US',
        '--accept-lang=en-US,en',
    ]

    # Intentionally EXCLUDED (bot signals):
    # --disable-web-security          (massive signal)
    # --ignore-certificate-errors     (MITM signal)
    # --force-webrtc-ip-handling-policy (unusual, detectable)
    # --disable-blink-features=AutomationControlled (UC handles this already)

    logger.info("Chrome flags being used:")
    for flag in flags:
        logger.info(f"  {flag}")
    logger.info("Intentionally excluded: --disable-web-security, --ignore-certificate-errors")

    for flag in flags:
        options.add_argument(flag)

    # Proxy setup — Chrome extension method for authenticated proxies
    if proxy_host and proxy_port and proxy_user and proxy_pass:
        logger.info(f"Setting up authenticated proxy extension: {proxy_host}:{proxy_port}")
        ext_dir = _create_proxy_extension(proxy_host, proxy_port, proxy_user, proxy_pass)
        options.add_argument(f'--load-extension={ext_dir}')
    elif proxy_host and proxy_port:
        logger.info(f"Setting up unauthenticated proxy: {proxy_host}:{proxy_port}")
        options.add_argument(f'--proxy-server=http://{proxy_host}:{proxy_port}')
    else:
        logger.info("No proxy — using direct connection")

    options.add_experimental_option("prefs", {
        "profile.default_content_setting_values.media_stream_mic": 1,
        "profile.default_content_setting_values.media_stream_camera": 1,
        "profile.default_content_setting_values.geolocation": 1,
        "profile.default_content_setting_values.notifications": 2,
    })

    options.page_load_strategy = 'eager'
    options.set_capability('goog:loggingPrefs', {'browser': 'ALL'})

    # ── Launch Chrome ───────────────────────────────────────────
    logger.info("\nLaunching undetected Chrome...")
    driver = None
    try:
        driver = uc.Chrome(
            options=options,
            use_subprocess=True,
            patcher_force_close=True,
        )
        logger.info("Chrome launched successfully")

        wait = WebDriverWait(driver, 20)
        actions = ActionChains(driver)

        # ── Step 1: Inject all spoofing before any navigation ───
        logger.info("\n[STEP 1] Injecting fingerprint spoofing...")
        inject_all_spoofing(driver)

        # Set timezone to match a US residential location
        try:
            driver.execute_cdp_cmd('Emulation.setTimezoneOverride', {
                'timezoneId': 'America/New_York'
            })
            logger.info("  ✓ Timezone set to America/New_York")
        except Exception as e:
            logger.warning(f"  ✗ Timezone override failed: {e}")

        # Grant permissions via CDP
        try:
            driver.execute_cdp_cmd('Browser.grantPermissions', {
                'origin': 'https://meet.google.com',
                'permissions': ['videoCapture', 'audioCapture', 'notifications']
            })
            logger.info("  ✓ CDP permissions granted for meet.google.com")
        except Exception as e:
            logger.warning(f"  ✗ CDP permissions failed: {e}")

        # Check navigator.webdriver
        webdriver_flag = driver.execute_script("return navigator.webdriver")
        if webdriver_flag:
            logger.error("  ✗ navigator.webdriver is TRUE — UC patching failed!")
        else:
            logger.info("  ✓ navigator.webdriver is hidden (False/undefined)")

        # ── Step 2: Profile warmup with real interactions ───────
        logger.info("\n[STEP 2] Profile warmup...")

        driver.get("https://www.google.com")
        time.sleep(random.uniform(2, 3))
        capture_and_log_browser_console(driver, "google.com load")

        # Simulate human mouse movement
        try:
            for _ in range(4):
                x_offset = random.randint(-200, 200)
                y_offset = random.randint(-100, 100)
                actions.move_by_offset(x_offset, y_offset).perform()
                time.sleep(random.uniform(0.2, 0.5))
            logger.info("  ✓ Human-like mouse movements performed")
        except Exception as e:
            logger.warning(f"  Mouse movement failed: {e}")

        # Do a real search
        try:
            search_box = wait.until(EC.presence_of_element_located((By.NAME, 'q')))
            search_box.click()
            time.sleep(0.3)
            search_box.send_keys('google meet')
            time.sleep(random.uniform(0.5, 1.0))
            search_box.send_keys(Keys.RETURN)
            time.sleep(random.uniform(2, 3))
            logger.info("  ✓ Google search performed")
        except Exception as e:
            logger.warning(f"  Search failed: {e}")

        # Check WebGL fingerprint BEFORE visiting meet
        driver.get("about:blank")
        time.sleep(0.5)
        webgl_check = driver.execute_script("""
            try {
                var canvas = document.createElement('canvas');
                var gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl');
                if (!gl) return {error: 'WebGL not available'};
                var debugInfo = gl.getExtension('WEBGL_debug_renderer_info');
                if (!debugInfo) return {error: 'WEBGL_debug_renderer_info not available'};
                return {
                    vendor: gl.getParameter(debugInfo.UNMASKED_VENDOR_WEBGL),
                    renderer: gl.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL),
                    standardVendor: gl.getParameter(gl.VENDOR),
                    standardRenderer: gl.getParameter(gl.RENDERER)
                };
            } catch(e) {
                return {error: e.message};
            }
        """)
        logger.info(f"\n  WebGL Fingerprint Check:")
        logger.info(f"    Result: {json.dumps(webgl_check, indent=2)}")
        if webgl_check.get('renderer', '').lower().find('swiftshader') != -1:
            logger.error("  ✗ SWIFTSHADER STILL VISIBLE — spoof did not work!")
        elif webgl_check.get('renderer', ''):
            logger.info(f"  ✓ WebGL renderer looks clean: {webgl_check.get('renderer')}")

        # Check navigator properties
        nav_check = driver.execute_script("""
            return {
                webdriver: navigator.webdriver,
                platform: navigator.platform,
                hardwareConcurrency: navigator.hardwareConcurrency,
                deviceMemory: navigator.deviceMemory,
                pluginsLength: navigator.plugins.length,
                languages: navigator.languages,
                userAgent: navigator.userAgent
            };
        """)
        logger.info(f"\n  Navigator Fingerprint Check:")
        for key, val in nav_check.items():
            if key == 'userAgent':
                flag = "✓" if 'Headless' not in str(val) else "✗ HEADLESS IN UA"
                logger.info(f"    {flag} {key}: {str(val)[:100]}")
            elif key == 'pluginsLength':
                flag = "✓" if int(val or 0) > 0 else "✗ ZERO PLUGINS (bot signal)"
                logger.info(f"    {flag} {key}: {val}")
            elif key == 'webdriver':
                flag = "✓" if not val else "✗ WEBDRIVER EXPOSED"
                logger.info(f"    {flag} {key}: {val}")
            else:
                logger.info(f"    - {key}: {val}")

        # Visit meet.google.com homepage
        driver.get("https://meet.google.com")
        time.sleep(random.uniform(3, 4))
        capture_and_log_browser_console(driver, "meet.google.com homepage")
        driver.save_screenshot("/tmp/meet_diag/step2_meet_homepage.png")
        logger.info("  ✓ meet.google.com homepage visited")
        logger.info("  Screenshot: /tmp/meet_diag/step2_meet_homepage.png")

        # ── Step 3: Navigate to meeting ─────────────────────────
        logger.info(f"\n[STEP 3] Navigating to meeting: {meet_link}")
        driver.get(meet_link)
        time.sleep(random.uniform(1.5, 2.5))

        # Trigger getUserMedia early for user gesture
        try:
            driver.execute_script("""
                navigator.mediaDevices.getUserMedia({audio: true, video: true})
                    .then(s => console.log('[DIAG] getUserMedia success, tracks:', s.getTracks().length))
                    .catch(e => console.log('[DIAG] getUserMedia failed:', e.name, e.message));
                
                var ctx = new AudioContext();
                ctx.resume().then(() => console.log('[DIAG] AudioContext resumed:', ctx.state));
            """)
        except Exception as e:
            logger.warning(f"  getUserMedia trigger failed: {e}")

        # Human gesture
        try:
            body = driver.find_element(By.TAG_NAME, 'body')
            actions.move_to_element(body).click().perform()
        except:
            pass

        # Wait for page render
        logger.info("  Waiting for Meet page to render...")
        time.sleep(8)

        capture_and_log_browser_console(driver, "meet page initial load")
        driver.save_screenshot("/tmp/meet_diag/step3_meet_loaded.png")
        logger.info("  Screenshot: /tmp/meet_diag/step3_meet_loaded.png")

        # Log WebRTC device check now that we're on meet
        try:
            driver.execute_script(LOG_WEBRTC)
            time.sleep(1)
        except:
            pass

        # ── Step 4: Enter name ───────────────────────────────────
        logger.info("\n[STEP 4] Entering bot name...")
        bot_name = "Mark's Notetaker"
        name_entered = False

        name_xpaths = [
            "//input[@placeholder='Your name' or @aria-label='Your name']"
        ]
        for xpath in name_xpaths:
            try:
                name_input = WebDriverWait(driver, 5).until(
                    EC.visibility_of_element_located((By.XPATH, xpath))
                )
                name_input.clear()
                time.sleep(0.3)
                # Type like a human
                for char in bot_name:
                    name_input.send_keys(char)
                    time.sleep(random.uniform(0.05, 0.15))
                name_entered = True
                logger.info(f"  ✓ Name entered: '{bot_name}' using xpath: {xpath}")
                break
            except TimeoutException:
                continue

        if not name_entered:
            logger.error("  ✗ Could not find name input field")
            driver.save_screenshot("/tmp/meet_diag/step4_no_name_field.png")

        time.sleep(1)
        capture_and_log_browser_console(driver, "after name entry")
        driver.save_screenshot("/tmp/meet_diag/step4_name_entered.png")

        # ── Step 5: Click join ───────────────────────────────────
        logger.info("\n[STEP 5] Clicking join button...")
        join_clicked = False

        join_xpaths = [
            "//button[.//span[contains(text(),'Ask to join') or contains(text(),'Join now')]]",
            "//button[@jsname='Qx7uuf']"
        ]
        for xpath in join_xpaths:
            try:
                join_btn = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, xpath))
                )
                # Human-like: move to element, pause, click
                actions.move_to_element(join_btn).pause(random.uniform(0.3, 0.7)).click().perform()
                join_clicked = True
                logger.info(f"  ✓ Join button clicked using xpath: {xpath}")
                break
            except TimeoutException:
                continue

        if not join_clicked:
            logger.error("  ✗ Could not find join button")
            driver.save_screenshot("/tmp/meet_diag/step5_no_join_button.png")

        # ── Step 6: Wait and observe result ─────────────────────
        logger.info("\n[STEP 6] Waiting for result (15 seconds)...")
        for i in range(3):
            time.sleep(5)
            capture_and_log_browser_console(driver, f"post-join wait {(i+1)*5}s")
            driver.save_screenshot(f"/tmp/meet_diag/step6_result_{(i+1)*5}s.png")
            logger.info(f"  Screenshot at {(i+1)*5}s: /tmp/meet_diag/step6_result_{(i+1)*5}s.png")

        # ── Step 7: Final diagnosis ──────────────────────────────
        logger.info("\n[STEP 7] Final diagnosis...")
        result = check_join_result(driver, wait)

        logger.info("\n" + "=" * 60)
        logger.info("DIAGNOSTIC RESULT")
        logger.info("=" * 60)
        logger.info(f"Status:     {result['status'].upper()}")
        logger.info(f"Reason:     {result.get('reason', 'unknown')}")
        logger.info(f"URL:        {result.get('current_url', 'unknown')}")
        logger.info(f"Title:      {result.get('page_title', 'unknown')}")
        logger.info(f"Indicators: {result.get('indicators', [])}")

        if result['status'] == 'rejected_hard':
            logger.error("\n*** BOT WAS HARD REJECTED ***")
            logger.error("CreateMeetingDevice likely returned 403")
            logger.error("reCAPTCHA score was below Google's minimum threshold")
            logger.error("Check the [DIAG][RECAPTCHA] and [DIAG][NETWORK] logs above for token details")
        elif result['status'] == 'in_lobby':
            logger.info("\n*** BOT REACHED THE LOBBY ***")
            logger.info("reCAPTCHA score was above minimum threshold")
            logger.info("CreateMeetingDevice succeeded")
            logger.info("Host needs to admit the bot")
        elif result['status'] == 'joined':
            logger.info("\n*** BOT SUCCESSFULLY JOINED ***")
        else:
            logger.warning("\n*** UNKNOWN RESULT — check screenshots ***")

        logger.info("=" * 60)
        logger.info(f"\nAll logs saved to: {log_path}")
        logger.info("All screenshots saved to: /tmp/meet_diag/")

        time.sleep(3)

    except Exception as e:
        logger.error(f"Diagnostic failed with exception: {e}", exc_info=True)
        if driver:
            try:
                driver.save_screenshot("/tmp/meet_diag/exception.png")
            except:
                pass
    finally:
        if driver:
            try:
                capture_and_log_browser_console(driver, "final cleanup")
                driver.quit()
                logger.info("Browser closed.")
            except:
                pass


def _create_proxy_extension(proxy_host, proxy_port, proxy_user, proxy_pass):
    manifest = json.dumps({
        "version": "1.0.0",
        "manifest_version": 2,
        "name": "Chrome Proxy",
        "permissions": ["proxy", "tabs", "unlimitedStorage", "storage",
                        "<all_urls>", "webRequest", "webRequestBlocking"],
        "background": {"scripts": ["background.js"]},
        "minimum_chrome_version": "22.0.0"
    })
    background = """
    var config = {
        mode: "fixed_servers",
        rules: {
            singleProxy: { scheme: "http", host: "%s", port: parseInt(%s) },
            bypassList: ["localhost"]
        }
    };
    chrome.proxy.settings.set({value: config, scope: "regular"}, function() {});
    function callbackFn(details) {
        return { authCredentials: { username: "%s", password: "%s" } };
    }
    chrome.webRequest.onAuthRequired.addListener(callbackFn, {urls: ["<all_urls>"]}, ['blocking']);
    """ % (proxy_host, proxy_port, proxy_user, proxy_pass)

    ext_dir = "/tmp/proxy_ext"
    os.makedirs(ext_dir, exist_ok=True)
    with open(os.path.join(ext_dir, "manifest.json"), "w") as f:
        f.write(manifest)
    with open(os.path.join(ext_dir, "background.js"), "w") as f:
        f.write(background)
    logger.info(f"Proxy extension created at {ext_dir}")
    return ext_dir


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Google Meet Bot Detection Diagnostic')
    parser.add_argument('--meet-link', required=True, help='Full Google Meet URL')
    parser.add_argument('--proxy-host', help='Proxy hostname or IP')
    parser.add_argument('--proxy-port', type=int, help='Proxy port')
    parser.add_argument('--proxy-user', help='Proxy username')
    parser.add_argument('--proxy-pass', help='Proxy password')
    args = parser.parse_args()

    run_diagnostic(
        meet_link=args.meet_link,
        proxy_host=args.proxy_host,
        proxy_port=args.proxy_port,
        proxy_user=args.proxy_user,
        proxy_pass=args.proxy_pass,
    )