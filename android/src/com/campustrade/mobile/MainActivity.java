package com.campustrade.mobile;

import android.app.Activity;
import android.content.Intent;
import android.net.Uri;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;

/** 校园易物移动版：用一个 WebView 承载 mobile/ 下的 H5，连接 SQLite 后端的 HTTP API。 */
public class MainActivity extends Activity {
    private WebView web;
    private ValueCallback<Uri[]> fileCallback;
    private static final int FILE_PICK = 1001;
    /** 部署在 CloudBase 云托管的公网地址；打不开时回退到 APK 内置离线页。 */
    private static final String CLOUD_URL = "https://campus-trade-374059-10-1497056853.sh.run.tcloudbase.com/";
    private static final String LOCAL_URL = "file:///android_asset/www/index.html";
    private static final int APP_VERSION_CODE = 54;
    private static final String APP_VERSION_NAME = "1.4.50";

    /** 局域网测试包可内置 launch_url.txt 指定本机 HTTP 地址；普通包仍打开云端地址。 */
    private String launchUrl() {
        try (InputStream in = getAssets().open("launch_url.txt")) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buf = new byte[256];
            int n;
            while ((n = in.read(buf)) > 0) {
                out.write(buf, 0, n);
            }
            String url = new String(out.toByteArray(), "UTF-8").trim();
            if (!url.isEmpty()) {
                return url;
            }
        } catch (Exception ignored) {
        }
        return CLOUD_URL;
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        WebView.setWebContentsDebuggingEnabled(true);
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(true);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);
        web.setBackgroundColor(0xFFF4F5F9);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onReceivedError(WebView view, android.webkit.WebResourceRequest request,
                                        android.webkit.WebResourceError error) {
                super.onReceivedError(view, request, error);
                if (request != null && request.isForMainFrame() && web != null) {
                    web.loadUrl(LOCAL_URL);
                }
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback,
                                             FileChooserParams params) {
                if (fileCallback != null) {
                    fileCallback.onReceiveValue(null);
                }
                fileCallback = callback;
                try {
                    Intent i = params.createIntent();
                    startActivityForResult(i, FILE_PICK);
                } catch (Exception e) {
                    fileCallback = null;
                    return false;
                }
                return true;
            }
        });
        // 暴露给 H5 的版本桥：用于判断 APK 是否有新版本、以及打开下载链接
        web.addJavascriptInterface(new Object() {
            @JavascriptInterface
            public String getVersionCode() {
                return String.valueOf(APP_VERSION_CODE);
            }

            @JavascriptInterface
            public String getVersionName() {
                return APP_VERSION_NAME;
            }

            @JavascriptInterface
            public void openUrl(String url) {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
                } catch (Exception ignored) {
                }
            }
        }, "AndroidBridge");
        setContentView(web);
        web.loadUrl(launchUrl());
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode == FILE_PICK) {
            if (fileCallback != null) {
                Uri[] results = null;
                if (resultCode == RESULT_OK && data != null && data.getData() != null) {
                    results = new Uri[] { data.getData() };
                }
                fileCallback.onReceiveValue(results);
                fileCallback = null;
            }
            return;
        }
        super.onActivityResult(requestCode, resultCode, data);
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
