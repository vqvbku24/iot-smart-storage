#pragma once

// Start the local web server (T07) with the routes from docs/PROTOCOL.md 5.2.
void web_server_begin();

// Must be called from loop().
void web_server_handle();
