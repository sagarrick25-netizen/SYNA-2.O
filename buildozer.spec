[app]

# SYNA 2.0 — Android test build
title = SYNA 2.0
package.name = syna
package.domain = com.sagarrick25

# main.py is in the same directory as this buildozer.spec
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,ttf,otf,gif,glsl
source.exclude_exts = pyc,pyo
source.exclude_dirs = .kivy,__pycache__,bin,build,.buildozer,venv,.venv
source.exclude_patterns = *.pyc,*.pyo,*.log

version = 0.1.0

# Python + Kivy application dependencies.
# KivyMD is required by main.py and multiple UI modules.
requirements = python3,kivy==2.3.1,kivymd==2.0.0,materialyoucolor==3.0.3,materialshapes,pycairo,pillow,exceptiongroup,asyncgui,asynckivy,android

# Portrait Android application.
orientation = portrait

# Hide Android's top status bar (including the clock) for app fullscreen.
# The Android navigation/gesture bar may still be controlled by the OS.
fullscreen = 1

# Do not specify an icon: Buildozer/python-for-android will use its default.
# icon.filename =

# Android package configuration
android.permissions = android.permission.INTERNET
android.api = 36
android.minapi = 24
android.ndk = 28c
android.accept_sdk_license = True
android.archs = arm64-v8a, armeabi-v7a
android.allow_backup = False

# Keep the SDL2 bootstrap used by Kivy.
p4a.bootstrap = sdl2

# Use the updated python-for-android branch to address the previous
# temporary build-environment pip/capture_logging failure.
p4a.branch = develop

[buildozer]

# Log level (0 = error only, 2 = debug)
log_level = 2
warn_on_root = 1
