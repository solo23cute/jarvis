package com.thatladybear.jarvis;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;

/**
 * Serves ONLY the game APKs Jarvis itself downloaded into its own
 * JarvisGames folder, so Android's installer can read one when Solo taps
 * Install (the engine delivery flow). Nothing else on the phone is
 * reachable through this provider: names are cleaned, must end in .apk,
 * and must live in that one folder. Read-only, not exported.
 */
public class ApkProvider extends ContentProvider {

    @Override public boolean onCreate() { return true; }

    private File apkFile(Uri uri) {
        if (getContext() == null || uri == null) return null;
        String name = uri.getLastPathSegment();
        if (name == null) return null;
        name = name.replaceAll("[^A-Za-z0-9._-]", "-");
        if (!name.endsWith(".apk")) return null;
        File dir = new File(getContext().getExternalFilesDir(null), "JarvisGames");
        return new File(dir, name);
    }

    @Override public ParcelFileDescriptor openFile(Uri uri, String mode)
            throws FileNotFoundException {
        File f = apkFile(uri);
        if (f == null || !f.exists() || !"r".equals(mode))
            throw new FileNotFoundException("No such game APK");
        return ParcelFileDescriptor.open(f, ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override public Cursor query(Uri uri, String[] projection, String selection,
                                  String[] selectionArgs, String sortOrder) {
        File f = apkFile(uri);
        MatrixCursor cursor = new MatrixCursor(
                new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE});
        if (f != null && f.exists()) cursor.addRow(new Object[]{f.getName(), f.length()});
        return cursor;
    }

    @Override public String getType(Uri uri) {
        return "application/vnd.android.package-archive";
    }

    @Override public Uri insert(Uri uri, ContentValues values) { return null; }

    @Override public int delete(Uri uri, String selection, String[] selectionArgs) { return 0; }

    @Override public int update(Uri uri, ContentValues values, String selection,
                                String[] selectionArgs) { return 0; }
}
