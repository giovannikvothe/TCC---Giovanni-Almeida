package lab;

import android.app.Instrumentation;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.os.Bundle;
import org.json.JSONObject;
import java.io.File;
import java.security.KeyStore;
import java.util.Enumeration;
import java.util.Map;

/** Inspecao somente leitura do cadastro ficticio, dentro do app alvo assinado com a mesma chave. */
public class StorageProbe extends Instrumentation {
    @Override public void onCreate(Bundle args) { super.onCreate(args); start(); }
    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            Context ctx = getTargetContext();
            JSONObject report = new JSONObject();
            report.put("package", ctx.getPackageName());
            report.put("versionName", ctx.getPackageManager().getPackageInfo(ctx.getPackageName(), 0).versionName);
            File file = ctx.getDatabasePath("RKStorage");
            report.put("legacyDatabaseExists", file.isFile());
            boolean legacyPresent = false;
            boolean legacyFictional = false;
            if (file.isFile()) {
                SQLiteDatabase db = SQLiteDatabase.openDatabase(file.toString(), null, SQLiteDatabase.OPEN_READONLY);
                Cursor c = db.query("catalystLocalStorage", new String[]{"value"}, "key=?", new String[]{"@wifi_token_user_data"}, null, null, null);
                if (c.moveToFirst()) {
                    legacyPresent = true;
                    JSONObject profile = new JSONObject(c.getString(0));
                    legacyFictional = "Maria Silva Santos".equals(profile.optString("fullName"))
                        && "15/05/1995".equals(profile.optString("birthDate"))
                        && "12345678901".equals(profile.optString("cpf").replaceAll("[^0-9]", ""));
                }
                c.close(); db.close();
            }
            report.put("legacyKeyPresent", legacyPresent);
            report.put("legacyMatchesFictionalProfile", legacyFictional);
            boolean encryptedPresent = false, hasCiphertext = false, hasIv = false, plaintextFound = false;
            for (Map.Entry<String, ?> entry : ctx.getSharedPreferences("SecureStore", Context.MODE_PRIVATE).getAll().entrySet()) {
                if (!entry.getKey().endsWith("wifi_token_user_data")) continue;
                encryptedPresent = true;
                String raw = String.valueOf(entry.getValue());
                JSONObject value = new JSONObject(raw);
                hasCiphertext = value.optString("ct").length() > 0;
                hasIv = value.optString("iv").length() > 0;
                plaintextFound = raw.contains("Maria Silva Santos") || raw.contains("12345678901");
                report.put("encryptionScheme", value.optString("scheme"));
            }
            report.put("secureEntryPresent", encryptedPresent);
            report.put("hasCiphertext", hasCiphertext);
            report.put("hasIv", hasIv);
            report.put("fictionalPlaintextInSecureEntry", plaintextFound);
            KeyStore store = KeyStore.getInstance("AndroidKeyStore"); store.load(null);
            boolean keyPresent = false;
            Enumeration<String> aliases = store.aliases();
            while (aliases.hasMoreElements()) if (aliases.nextElement().startsWith("AES/GCM/NoPadding:")) keyPresent = true;
            report.put("androidKeystoreAesKeyPresent", keyPresent);
            result.putString("report", report.toString());
            finish(-1, result);
        } catch (Throwable error) {
            result.putString("error", error.toString()); finish(0, result);
        }
    }
}
