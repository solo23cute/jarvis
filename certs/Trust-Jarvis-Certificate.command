#!/bin/bash
# Add the self-signed Jarvis certificate to your Mac login keychain as trusted.
cd "$(dirname "$0")" || exit 1
security add-trusted-cert -d -r trustRoot -k "$HOME/Library/Keychains/login.keychain-db" "Jarvis-CodeSigning.crt"
status=$?
if [ $status -eq 0 ]; then
  echo "The Jarvis certificate is now trusted on this Mac."
else
  echo "The certificate was not added (code $status). You can still right-click Jarvis > Open."
fi
read -r -p "Press Enter to close..."
