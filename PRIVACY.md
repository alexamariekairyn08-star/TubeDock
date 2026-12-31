# Privacy and permissions

TubeDock runs on your computer and does not operate a cloud download service.

- **nativeMessaging:** sends download/processing requests to the registered local TubeDock process.
- **storage:** stores preferences, queue state, selected tracks, paths, progress and history locally.
- **activeTab / sidePanel:** integrates the current video page and displays the manager.
- **cookies and YouTube host permissions:** when the session reuse option is on (the default in 3.1.0), explicit user actions may use the current YouTube session to resolve content that the user is entitled to access. Turn the option off in the download panel if not needed. Session values are passed to the local process, not returned to page scripts or written to task history by design. Never share them.
- Thumbnails request the YouTube image host; engine updates contact PyPI only when explicitly requested.
- Files are saved locally (by default in ~/Downloads/TubeDock). Clearing history does not delete downloaded files.

Please use the extension only for content where you have permission and comply with site terms. It does not support DRM.
