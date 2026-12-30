package id.nexcloud.android

import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.OpenableColumns
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.darkColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

private const val API = "https://nexcloud-cloud.akmaludienramadhan1.workers.dev"

data class CloudFile(val id: String, val name: String, val size: Long)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme(colorScheme = darkColorScheme()) {
                Surface(modifier = Modifier.fillMaxSize()) {
                    NexCloudApp()
                }
            }
        }
    }
}

private fun fmtSize(bytes: Long): String = when {
    bytes < 1024 -> "$bytes B"
    bytes < 1024L * 1024 -> "%.1f KB".format(bytes / 1024.0)
    bytes < 1024L * 1024 * 1024 -> "%.1f MB".format(bytes / 1048576.0)
    else -> "%.2f GB".format(bytes / 1073741824.0)
}

private suspend fun httpJson(
    path: String,
    method: String = "GET",
    token: String = "",
    body: JSONObject? = null
): JSONObject = withContext(Dispatchers.IO) {
    val conn = URL(API + path).openConnection() as HttpURLConnection
    conn.requestMethod = method
    conn.setRequestProperty("content-type", "application/json")
    if (token.isNotEmpty()) conn.setRequestProperty("authorization", "Bearer $token")
    if (body != null) {
        conn.doOutput = true
        conn.outputStream.use { it.write(body.toString().toByteArray()) }
    }
    val stream = if (conn.responseCode in 200..299) conn.inputStream else conn.errorStream
    val text = stream?.bufferedReader()?.readText() ?: "{}"
    val json = JSONObject(text)
    if (conn.responseCode !in 200..299) {
        throw Exception(json.optString("error", "HTTP ${conn.responseCode}"))
    }
    json
}

private suspend fun putStream(url: String, input: InputStream, length: Long): String? =
    withContext(Dispatchers.IO) {
        val conn = URL(url).openConnection() as HttpURLConnection
        conn.requestMethod = "PUT"
        conn.doOutput = true
        conn.setFixedLengthStreamingMode(length)
        conn.outputStream.use { out -> input.copyTo(out, 64 * 1024) }
        if (conn.responseCode !in 200..299) {
            throw Exception("PUT ke B2 gagal: HTTP ${conn.responseCode}")
        }
        conn.getHeaderField("ETag")
    }

@Composable
fun NexCloudApp() {
    val context = LocalContext.current
    val prefs = remember { context.getSharedPreferences("nexcloud", Context.MODE_PRIVATE) }
    var token by remember { mutableStateOf(prefs.getString("token", "") ?: "") }
    var password by remember { mutableStateOf("") }
    var files by remember { mutableStateOf<List<CloudFile>>(emptyList()) }
    var used by remember { mutableStateOf(0L) }
    var quota by remember { mutableStateOf(1L) }
    var busy by remember { mutableStateOf(false) }
    val log = remember { mutableStateListOf<String>() }
    val scope = rememberCoroutineScope()

    fun say(message: String) {
        log.add(message)
        while (log.size > 30) log.removeAt(0)
    }

    suspend fun refresh() {
        val providers = httpJson("/providers", token = token)
        val first = providers.getJSONArray("providers").getJSONObject(0)
        used = first.getLong("used_bytes")
        quota = first.getLong("quota_bytes")
        val arr = httpJson("/files", token = token).getJSONArray("files")
        files = (0 until arr.length()).map {
            val f = arr.getJSONObject(it)
            CloudFile(f.getString("id"), f.getString("name"), f.getLong("size"))
        }
    }

    LaunchedEffect(token) {
        if (token.isNotEmpty()) {
            try {
                refresh()
            } catch (e: Exception) {
                say("Error: ${e.message}")
            }
        }
    }

    suspend fun upload(uri: Uri) {
        var name = "file"
        var size = 0L
        context.contentResolver.query(uri, null, null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) {
                val nameIdx = cursor.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                val sizeIdx = cursor.getColumnIndex(OpenableColumns.SIZE)
                if (nameIdx >= 0) name = cursor.getString(nameIdx)
                if (sizeIdx >= 0) size = cursor.getLong(sizeIdx)
            }
        }
        say("Upload $name (${fmtSize(size)})...")
        val up = httpJson(
            "/uploads", "POST", token,
            JSONObject().put("name", name).put("size", size)
        )
        val uploadId = up.getString("upload_id")
        try {
            if (up.getString("mode") == "single") {
                val input = context.contentResolver.openInputStream(uri)
                    ?: throw Exception("file tidak bisa dibuka")
                input.use { putStream(up.getString("put_url"), it, size) }
                httpJson("/uploads/$uploadId/complete", "POST", token, JSONObject())
            } else {
                val partSize = up.getLong("part_size")
                val partCount = up.getInt("part_count")
                val parts = JSONArray()
                val input = context.contentResolver.openInputStream(uri)
                    ?: throw Exception("file tidak bisa dibuka")
                input.use { stream ->
                    for (i in 1..partCount) {
                        val remaining = size - (i - 1) * partSize
                        val length = minOf(partSize, remaining)
                        val chunk = stream.readNBytes(length.toInt())
                        val part = httpJson("/uploads/$uploadId/parts/$i", "POST", token, JSONObject())
                        val etag = putStream(
                            part.getString("put_url"),
                            chunk.inputStream(),
                            chunk.size.toLong()
                        )
                        parts.put(
                            JSONObject().put("part_number", i).put("etag", etag)
                        )
                        say("Bagian $i/$partCount selesai.")
                    }
                }
                httpJson(
                    "/uploads/$uploadId/complete", "POST", token,
                    JSONObject().put("parts", parts)
                )
            }
            say("Upload selesai: $name")
        } catch (e: Exception) {
            runCatching { httpJson("/uploads/$uploadId", "DELETE", token) }
            throw e
        }
    }

    val picker = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenMultipleDocuments()
    ) { uris ->
        if (uris.isEmpty()) return@rememberLauncherForActivityResult
        scope.launch {
            busy = true
            try {
                for (uri in uris) upload(uri)
                refresh()
            } catch (e: Exception) {
                say("Error upload: ${e.message}")
            } finally {
                busy = false
            }
        }
    }

    Column(modifier = Modifier.padding(16.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Text("NexCloud", style = MaterialTheme.typography.headlineMedium)
            if (token.isNotEmpty()) {
                TextButton(onClick = {
                    prefs.edit().remove("token").apply()
                    token = ""
                    files = emptyList()
                }) { Text("Keluar") }
            }
        }
        Spacer(Modifier.height(12.dp))

        if (token.isEmpty()) {
            Text("Cloud pribadi. File tersimpan di Backblaze B2 privat, kuota aman 9,5 GB, tanpa kartu.")
            Spacer(Modifier.height(12.dp))
            OutlinedTextField(
                value = password,
                onValueChange = { password = it },
                label = { Text("Password admin") },
                visualTransformation = PasswordVisualTransformation(),
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(12.dp))
            Button(
                enabled = !busy && password.isNotEmpty(),
                onClick = {
                    scope.launch {
                        busy = true
                        try {
                            val login = httpJson(
                                "/auth/login", "POST",
                                body = JSONObject().put("password", password)
                            )
                            val pair = httpJson(
                                "/auth/pair", "POST",
                                body = JSONObject()
                                    .put("code", login.getString("pairing_code"))
                                    .put("device_name", "NexCloud Android")
                                    .put("platform", "android")
                            )
                            val newToken = pair.getString("token")
                            prefs.edit().putString("token", newToken).apply()
                            token = newToken
                            say("Login berhasil, perangkat terdaftar.")
                        } catch (e: Exception) {
                            say("Error: ${e.message}")
                        } finally {
                            busy = false
                        }
                    }
                }
            ) { Text("Login perangkat ini") }
        } else {
            Text("Terpakai ${fmtSize(used)} dari ${fmtSize(quota)}")
            Spacer(Modifier.height(6.dp))
            LinearProgressIndicator(
                progress = { (used.toFloat() / quota.toFloat()).coerceIn(0f, 1f) },
                modifier = Modifier.fillMaxWidth()
            )
            Spacer(Modifier.height(12.dp))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(enabled = !busy, onClick = { picker.launch(arrayOf("*/*")) }) {
                    Text("Upload file")
                }
                Button(enabled = !busy, onClick = {
                    scope.launch {
                        try {
                            refresh()
                        } catch (e: Exception) {
                            say("Error: ${e.message}")
                        }
                    }
                }) { Text("Muat ulang") }
            }
            Spacer(Modifier.height(12.dp))
            LazyColumn(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                if (files.isEmpty()) {
                    item { Text("Belum ada file. Upload yang pertama.") }
                }
                items(files) { file ->
                    Card(modifier = Modifier.fillMaxWidth()) {
                        Column(modifier = Modifier.padding(12.dp)) {
                            Text(file.name)
                            Text(fmtSize(file.size), style = MaterialTheme.typography.bodySmall)
                            Row {
                                TextButton(onClick = {
                                    scope.launch {
                                        try {
                                            val d = httpJson("/files/${file.id}/download", token = token)
                                            context.startActivity(
                                                Intent(Intent.ACTION_VIEW, Uri.parse(d.getString("url")))
                                            )
                                        } catch (e: Exception) {
                                            say("Error: ${e.message}")
                                        }
                                    }
                                }) { Text("Download") }
                                TextButton(onClick = {
                                    scope.launch {
                                        try {
                                            httpJson("/files/${file.id}", "DELETE", token)
                                            say("${file.name} dipindah ke trash.")
                                            refresh()
                                        } catch (e: Exception) {
                                            say("Error: ${e.message}")
                                        }
                                    }
                                }) { Text("Trash") }
                            }
                        }
                    }
                }
            }
        }

        if (log.isNotEmpty()) {
            Spacer(Modifier.height(12.dp))
            Text(log.joinToString("\n"), style = MaterialTheme.typography.bodySmall)
        }
    }
}
