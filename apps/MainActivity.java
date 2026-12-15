package app.haru.study;

import android.app.Activity;
import android.os.Bundle;
import android.os.Build;
import android.view.*;
import android.widget.FrameLayout;
import android.webkit.*;
import android.content.SharedPreferences;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.util.Base64;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;
import java.util.concurrent.*;
import javax.crypto.*;
import javax.crypto.spec.GCMParameterSpec;
import javax.net.ssl.HttpsURLConnection;
import org.json.*;

public final class MainActivity extends Activity {
    private static final String ORIGIN="https://appassets.androidplatform.net/";
    private final ExecutorService io=Executors.newFixedThreadPool(2);
    private WebView web;
    private SQLiteDatabase db;
    private SharedPreferences prefs;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs=getSharedPreferences("services",MODE_PRIVATE);
        db=openOrCreateDatabase("haru.sqlite",MODE_PRIVATE,null);
        db.execSQL("CREATE TABLE IF NOT EXISTS courses(day TEXT PRIMARY KEY,body TEXT NOT NULL)");
        db.execSQL("CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY,day TEXT,event TEXT,at TEXT DEFAULT CURRENT_TIMESTAMP)");
        FrameLayout root=new FrameLayout(this);
        root.setBackgroundColor(0xffe6f5ff);
        web=new WebView(this);
        root.addView(web);
        setContentView(root);
        if(Build.VERSION.SDK_INT>=35) root.setOnApplyWindowInsetsListener((v,insets)->{
            android.graphics.Insets i=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout()|WindowInsets.Type.ime());
            v.setPadding(i.left,i.top,i.right,i.bottom);
            return WindowInsets.CONSUMED;
        });
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR|View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        WebSettings config=web.getSettings();
        config.setJavaScriptEnabled(true);
        config.setDomStorageEnabled(true);
        config.setAllowFileAccess(false);
        config.setAllowContentAccess(false);
        config.setMediaPlaybackRequiresUserGesture(false);
        web.setWebChromeClient(new WebChromeClient());
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest r){
                return !r.getUrl().toString().equals(ORIGIN);
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest r){
                String url=r.getUrl().toString();
                if(url.startsWith(ORIGIN)){
                    String path=url.substring(ORIGIN.length());
                    if(path.isEmpty())path="index.html";
                    if(!path.contains("..")&&path.matches("[a-zA-Z0-9._/-]+")){
                        String type=path.endsWith(".js")?"application/javascript":path.endsWith(".css")?"text/css":path.endsWith(".webp")?"image/webp":path.endsWith(".mp3")?"audio/mpeg":path.endsWith(".json")?"application/json":"text/html";
                        try{
                            WebResourceResponse result=new WebResourceResponse(type,type.startsWith("audio")||type.startsWith("image")?null:"UTF-8",getAssets().open(path));
                            result.setResponseHeaders(Collections.singletonMap("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; media-src 'self' blob:; img-src 'self' data:; frame-src 'none'; object-src 'none'; base-uri 'none'"));
                            return result;
                        }catch(IOException ignored){}
                    }
                }
                return new WebResourceResponse("text/plain","UTF-8",404,"Not found",null,new ByteArrayInputStream(new byte[0]));
            }
        });
        web.addJavascriptInterface(new Device(),"HaruDevice");
        web.loadUrl(ORIGIN);
    }
    @Override public void onBackPressed(){
        web.evaluateJavascript("window.haruBack && window.haruBack()",value->{
            if(!"true".equals(value))moveTaskToBack(true);
        });
    }
    @Override protected void onPause(){web.evaluateJavascript("window.haruPause?.()",null);super.onPause();}
    @Override protected void onDestroy(){
        io.shutdownNow();
        web.destroy();
        db.close();
        super.onDestroy();
    }

    private synchronized SecretKey localKey() throws Exception{
        KeyStore ks=KeyStore.getInstance("AndroidKeyStore");
        ks.load(null);
        String alias="haru-secrets";
        if(ks.containsAlias(alias))return (SecretKey)ks.getKey(alias,null);
        KeyGenerator gen=KeyGenerator.getInstance("AES","AndroidKeyStore");
        gen.init(new KeyGenParameterSpec.Builder(alias,KeyProperties.PURPOSE_ENCRYPT|KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return gen.generateKey();
    }
    private String seal(String raw)throws Exception{
        Cipher c=Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.ENCRYPT_MODE,localKey());
        return Base64.encodeToString(c.getIV(),Base64.NO_WRAP)+"."+Base64.encodeToString(c.doFinal(raw.getBytes(StandardCharsets.UTF_8)),Base64.NO_WRAP);
    }
    private String unseal(String enc)throws Exception{
        String[] parts=enc.split("[.]");
        Cipher c=Cipher.getInstance("AES/GCM/NoPadding");
        c.init(Cipher.DECRYPT_MODE,localKey(),new GCMParameterSpec(128,Base64.decode(parts[0],0)));
        return new String(c.doFinal(Base64.decode(parts[1],0)),StandardCharsets.UTF_8);
    }

    private JSONObject configFor(String name) throws Exception{
        boolean speech=name.equals("speech");
        if(!speech&&!name.equals("settings"))throw new IOException();
        JSONObject defaults=new JSONObject().put("url","https://api.openai.com/v1");
        if(speech)defaults.put("voice","alloy").put("model","tts-1");
        else defaults.put("model","gpt-4o-mini").put("goal","提高韩文识别速度、拼写和日常表达").put("level","初级").put("words",20).put("grammar",2).put("minutes",50);
        return new JSONObject(prefs.getString(name,defaults.toString()));
    }

    public final class Device {
        @JavascriptInterface public String read(String day){
            boolean all="*".equals(day);
            StringBuilder out=new StringBuilder();
            try(Cursor c=db.rawQuery("SELECT body FROM courses "+(all?"ORDER BY day":"WHERE day=?"),all?null:new String[]{day})){
                while(c.moveToNext()){
                    if(out.length()>0)out.append(',');
                    out.append(c.getString(0));
                }
            }
            return all?"["+out+"]":out.toString();
        }
        @JavascriptInterface public boolean write(String day,String data,String event){
            db.beginTransaction();
            try{
                db.execSQL("INSERT OR REPLACE INTO courses(day,body) VALUES (?,?)",new Object[]{day,data});
                db.execSQL("INSERT INTO history(day,event) VALUES (?,?)",new Object[]{day,event});
                db.setTransactionSuccessful();
                return true;
            }catch(Exception ex){return false;}
            finally{db.endTransaction();}
        }
        @JavascriptInterface public String config(String name,String changes){
            try{
                JSONObject conf=configFor(name);
                String secret=conf.optString("credential","");
                conf.remove("credential");
                if(!changes.isEmpty()){
                    JSONObject input=new JSONObject(changes);
                    String url=input.getString("url").trim().replaceAll("/+$","");
                    URL u=new URL(url);
                    if(!"https".equals(u.getProtocol())||u.getHost().isEmpty()||u.getUserInfo()!=null||u.getQuery()!=null||u.getRef()!=null)throw new IOException();
                    if(!url.equals(conf.getString("url")))secret="";
                    String key=input.optString("key","").trim();
                    if(input.optBoolean("clear"))secret="";
                    else if(!key.isEmpty())secret=seal(key);
                    for(Iterator<String> it=conf.keys();it.hasNext();){
                        String k=it.next();
                        if(input.has(k))conf.put(k,input.get(k));
                    }
                    conf.put("url",url);
                    if(!prefs.edit().putString(name,new JSONObject(conf.toString()).put("credential",secret).toString()).commit())throw new IOException();
                }
                return conf.put("configured",!secret.isEmpty()).toString();
            }catch(Exception e){return "{\"error\":\"保存失败，请使用有效的 HTTPS 地址并检查设备存储。\"}";}
        }
        @JavascriptInterface public void request(int id,String name,String params){
            io.execute(()->{
                String result="",error="";
                try{result=fetch(name,new JSONObject(params));}
                catch(Exception ex){error="服务请求失败，请检查网络、HTTPS 地址、模型及密钥。";}
                String call="window.haruReply("+id+","+JSONObject.quote(result)+","+JSONObject.quote(error)+")";
                runOnUiThread(()->{if(!isDestroyed())web.evaluateJavascript(call,null);});
            });
        }
    }

    private String fetch(String name,JSONObject input)throws Exception{
        boolean audio=name.equals("speech");
        JSONObject conf=configFor(name);
        String secret=unseal(conf.getString("credential"));
        JSONObject payload=new JSONObject().put("model",conf.getString("model"));
        if(audio)payload.put("input",input.getString("input")).put("voice",conf.getString("voice")).put("response_format","mp3");
        else payload.put("messages",input.getJSONArray("messages"));
        URL url=new URL(conf.getString("url")+(audio?"/audio/speech":"/chat/completions"));
        HttpsURLConnection conn=(HttpsURLConnection)url.openConnection();
        try{
            conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(15000);
            conn.setReadTimeout(150000);
            conn.setRequestMethod("POST");
            conn.setRequestProperty("Authorization","Bearer "+secret);
            conn.setRequestProperty("Content-Type","application/json");
            conn.setDoOutput(true);
            try(OutputStream out=conn.getOutputStream()){out.write(payload.toString().getBytes(StandardCharsets.UTF_8));}
            if(conn.getResponseCode()!=200)throw new IOException();
            ByteArrayOutputStream buffer=new ByteArrayOutputStream();
            try(InputStream in=conn.getInputStream()){
                byte[] chunk=new byte[8192];int n;
                while((n=in.read(chunk))!=-1){
                    if(buffer.size()+n>8000000)throw new IOException();
                    buffer.write(chunk,0,n);
                }
            }
            if(audio)return Base64.encodeToString(buffer.toByteArray(),Base64.NO_WRAP);
            String text=new JSONObject(buffer.toString("UTF-8")).getJSONArray("choices").getJSONObject(0).getJSONObject("message").getString("content");
            if(text.contains(secret))throw new IOException();
            return text;
        }finally{conn.disconnect();}
    }
}
