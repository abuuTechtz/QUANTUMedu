QUANTUMedu GitHub Actions starter

1. Extract this ZIP.
2. Upload main.py and buildozer.spec to the root of your private GitHub repository.
3. Upload your existing assets folder (keep its name exactly: assets) to the repository root.
4. Create the folder .github/workflows and upload build-apk.yml inside it.
5. Commit changes to the main branch.
6. Open the repository Actions tab and run/inspect "Build QUANTUMedu APK".

Security:
- The OpenAI API key has intentionally been removed from main.py. Do not paste a secret key into GitHub or ship it inside an APK. Use a secure backend for Quantum AI.
- The Firebase and Google Books keys are still present in main.py as provided; restrict Google API key usage in Google Cloud/Firebase settings.
- This workflow is a starting build configuration. If Android dependency/build errors appear, share the error log (not passwords or API keys) so it can be adjusted.
