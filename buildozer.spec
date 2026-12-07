[app]
title = QUANTUMedu
package.name = quantumedu
package.domain = tz.quantumedu
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,ttf,otf
version = 1.0.0
requirements = python3,kivy,requests
orientation = portrait
fullscreen = 0

# Android settings
android.permissions = INTERNET
android.api = 35
android.minapi = 23
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 1
