package app.haru.study;

import android.content.Context;
import android.content.res.AssetManager;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.net.Uri;
import android.webkit.WebResourceResponse;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import org.json.*;

final class Lexicon {
    private final Context context;
    private SQLiteDatabase db;
    private boolean closed;

    Lexicon(Context context) {
        this.context = context.getApplicationContext();
    }

    // Only called by WebView's request thread. Never touch the learner's database.
    private void open() throws IOException {
        if (db != null) return;
        File file = new File(context.getNoBackupFilesDir(), "lexicon-v1.sqlite");
        if (!file.isFile()) {
            File part = new File(file + ".part");
            try {
                try (InputStream in = context.getAssets().open("lexicon.sqlite", AssetManager.ACCESS_STREAMING);
                     FileOutputStream out = new FileOutputStream(part)) {
                    byte[] buffer = new byte[131072];
                    int count;
                    while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
                    out.getFD().sync();
                }
                if (!part.renameTo(file)) throw new IOException("dictionary install failed");
            } finally {
                part.delete();
            }
        }
        db = SQLiteDatabase.openDatabase(file.getPath(), null,
            SQLiteDatabase.OPEN_READONLY | SQLiteDatabase.NO_LOCALIZED_COLLATORS);
    }

    private void match(String lang, String key, int filter, JSONArray hits, HashSet<Integer> seen) throws JSONException {
        if (key.isEmpty() || key.length() > 150) return;
        String sql = "SELECT t.id,t.kind,e.body FROM terms t JOIN entries e ON e.id=t.id "+
            "WHERE t.lang=? AND t.key=? ORDER BY t.kind,t.priority,t.id LIMIT 48";
        try (Cursor c = db.rawQuery(sql, new String[]{lang,key})) {
            while (c.moveToNext() && hits.length() < 48) {
                int id = c.getInt(0), kind = c.getInt(1);
                if (seen.contains(id) || (filter >= 0 && kind != filter)) continue;
                JSONObject entry = new JSONObject(c.getString(2));
                if (filter >= 0 && lang.equals("ko") && (filter == 2 || key.endsWith("다"))
                    && !entry.optString("pos").matches("(보조 )?(동사|형용사)")) continue;
                hits.put(entry.put("id", id).put("kind", filter < 0 ? kind : -1));
                seen.add(id);
            }
        }
    }

    private JSONObject query(Uri uri) throws Exception {
        String lang = uri.getQueryParameter("lang"), q = uri.getQueryParameter("q");
        if (closed || lang == null || !lang.matches("ko|ja|en") || q == null || q.length()>150)
            throw new IOException("invalid request");
        open();
        JSONArray hits = new JSONArray(), near = new JSONArray();
        JSONObject result = new JSONObject().put("available",true).put("entries",hits).put("near",near);
        try (Cursor c = db.rawQuery("SELECT name,value FROM meta WHERE name IN (?, 'license')", new String[]{lang})) {
            while (c.moveToNext()) {
                if (lang.equals(c.getString(0))) result.put("count",c.getInt(1));
                else if (lang.equals("en")) result.put("license",c.getString(1));
            }
        }
        if (q.isEmpty()) return result;
        HashSet<Integer> seen = new HashSet<>();
        match(lang,q,-1,hits,seen);
        if (hits.length() == 0) {
            int budget = 24;
            for (String name : new String[]{"ending","form"}) {
                for (String form : uri.getQueryParameters(name)) {
                    if (--budget < 0) break;
                    match(lang,form,name.equals("ending") ? 2 : 0,hits,seen);
                }
            }
        }
        if (hits.length() == 0) {
            String sql = "SELECT key,kind FROM terms WHERE lang=? AND key>? AND key<? ORDER BY key LIMIT 160";
            try (Cursor c = db.rawQuery(sql,new String[]{lang,q,q+"\uDBFF\uDFFF"})) {
                String last = "";
                while (c.moveToNext() && near.length()<8) {
                    if (c.getInt(1)<=1 && !last.equals(c.getString(0))) near.put(last=c.getString(0));
                }
            }
        }
        return result;
    }

    synchronized WebResourceResponse lookup(Uri uri) {
        String json;
        try {
            json = query(uri).toString();
        } catch (Exception ex) {
            json = "{\"available\":false,\"entries\":[],\"near\":[]}";
        }
        return new WebResourceResponse("application/json","UTF-8",
            new ByteArrayInputStream(json.getBytes(StandardCharsets.UTF_8)));
    }

    synchronized void close() {
        closed = true;
        if (db != null) db.close();
    }
}
