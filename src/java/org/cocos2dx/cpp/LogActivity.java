package org.cocos2dx.cpp;

import android.app.AlertDialog;
import android.app.ActivityManager;
import android.app.ApplicationExitInfo;
import android.content.Intent;
import android.os.Bundle;
import android.os.Build;
import android.view.KeyEvent;
import android.widget.Toast;
import java.io.*;
import java.text.SimpleDateFormat;
import java.util.*;
import java.util.zip.*;

/** Local diagnostics only. No network upload or save/profile export. */
public class LogActivity extends AppActivity {
    private CastleSlots slots;
    private final android.os.Handler settingsHandler = new android.os.Handler(android.os.Looper.getMainLooper());
    private boolean settingsOpen;
    private final Runnable settingsPoll = new Runnable() { public void run() {
        try {
            File f=new File(getFilesDir(),"castle-settings-request.txt");
            if(!settingsOpen&&f.isFile()){
                String request=CastleSlots.read(f);if(!f.delete())throw new IOException("Request delete failed");
                showCastleSettings(request);
            }
        }catch(Exception e){android.util.Log.e("CastleSettings","Request failed",e);}
        settingsHandler.postDelayed(this,500);
    }};
    @Override public void onResume(){super.onResume();settingsHandler.removeCallbacks(settingsPoll);settingsHandler.post(settingsPoll);}
    @Override public void onPause(){settingsHandler.removeCallbacks(settingsPoll);super.onPause();}
    private void queueRestart(String command){
        if(command.equals("restore")&&!new File(getNoBackupFilesDir(),"castle-slots/snapshot.bin").isFile()){
            Toast.makeText(this,"尚未保存测试快照",Toast.LENGTH_LONG).show();return;
        }
        if(command.equals("snapshot")&&!new File(getFilesDir(),"castle-r4-state.bin").isFile()){
            Toast.makeText(this,"请先完成一次测试档战斗再保存快照",Toast.LENGTH_LONG).show();return;
        }
        String message="本操作会退出游戏，请随后手动重新打开。预置和快照仅用于测试档，正式档将保留。";
        if(command.startsWith("reset "))message="重置当前存档中的这座塔：清空所有楼层进度、奖杯、出战次数及死亡限制。其他塔不变。确认后退出游戏，请手动重新打开以应用。";
        if(command.startsWith("replay "))message="从当前已通关大层的第一层重新挑战，恢复该大层角色次数及死亡限制，保留奖杯和已解锁楼层。确认后退出游戏，请手动重新打开以应用。";
        new AlertDialog.Builder(this).setTitle("确认操作 / Restart required")
            .setMessage(message)
            .setNegativeButton("取消",null).setPositiveButton("保存指令并退出",(d,w)->{
                try { slots.queue(command); finishAffinity(); android.os.Process.killProcess(android.os.Process.myPid()); }
                catch(Exception e){Toast.makeText(this,"操作失败："+e.getMessage(),Toast.LENGTH_LONG).show();}
            }).show();
    }
    private void chooseCheckpoint(String[] lines){
        String[] labels=new String[lines.length-1];
        for(int i=1;i<lines.length;i++){String[] p=lines[i].split(" ");labels[i-1]="Floor "+p[1]+"–"+p[2];}
        new AlertDialog.Builder(this).setTitle("准备测试检查点 / 不改正式档")
            .setItems(labels,(d,i)->queueRestart("preset "+lines[0]+" "+lines[i+1].split(" ")[0]+" 0"))
            .setNegativeButton("取消",null).show();
    }
    private void showCastleSettings(String request) throws IOException {
        request=request.trim();
        if(request.startsWith("confirmed ")){
            String command=request.substring(10);
            if(command.equals("snapshot")){
                slots.snapshot();Toast.makeText(this,"Test snapshot saved",Toast.LENGTH_SHORT).show();return;
            }
            if(!(command.equals("formal")||command.equals("test")||command.equals("slaytest")||command.equals("restore")||command.matches("preset [0-9]+ [0-9]+ [01]")))
                throw new IOException("Invalid native settings command");
            if(command.equals("restore")&&(!slots.test()||!new File(getNoBackupFilesDir(),"castle-slots/snapshot.bin").isFile())){
                Toast.makeText(this,"No test snapshot to restore",Toast.LENGTH_LONG).show();return;
            }
            // The user already accepted the in-game confirmation. Only cache-
            // replacing test operations reach this path; no second system dialog.
            slots.queue(command);finishAffinity();android.os.Process.killProcess(android.os.Process.myPid());return;
        }
        if(request.matches("reset [0-9]+")||request.matches("replay [0-9]+ [0-9]+")){
            queueRestart(request);return;
        }
        String[] lines=request.trim().split("\\n");if(lines.length<2)throw new IOException("No checkpoints");
        boolean test=slots.test();settingsOpen=true;
        String[] choices={"难度规划（尚未开放）","测试：选择检查点","测试：准备最终小关前","测试：预置整塔已完成","保存测试进度快照","恢复测试进度快照",test?"退出测试，恢复正式档":"进入独立测试档"};
        new AlertDialog.Builder(this).setTitle("塔设置 / "+(test?"TEST 测试档":"正式档")+" · "+lines[0])
            .setItems(choices,(d,index)->{
                if(index==0)new AlertDialog.Builder(this).setTitle("难度规划 / Coming later")
                    .setMessage("当前仍为基础难度。后续：每级HP +10%、开局MP为0、攻击力-25%、大层/全塔每卡一次。尚未启用，不会修改本次战斗。")
                    .setPositiveButton("关闭",null).show();
                else if(index==1)chooseCheckpoint(lines);
                else if(index==2||index==3)queueRestart("preset "+lines[0]+" "+lines[lines.length-1].split(" ")[0]+" "+(index==3?1:0));
                else if(index==4||index==5){
                    if(!test)Toast.makeText(this,"请先进入测试档",Toast.LENGTH_LONG).show();
                    else queueRestart(index==4?"snapshot":"restore");
                }else queueRestart(test?"formal":"test");
            }).setNegativeButton("关闭",null).setOnDismissListener(d->settingsOpen=false).show();
    }
    private static final int EXPORT = 8208;
    private boolean volumeHeld, dialogOpen;
    private void startupMark(String point) {
        try {
            android.net.ConnectivityManager cm = (android.net.ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);
            android.net.NetworkInfo network = cm == null ? null : cm.getActiveNetworkInfo();
            File file = new File(getFilesDir(), "startup_timing.txt");
            if (file.length() > 262144) file.renameTo(new File(getFilesDir(), "startup_timing.txt.previous"));
            try (PrintWriter out = new PrintWriter(new FileOutputStream(file, true))) {
                out.println("wallMs=" + System.currentTimeMillis() + " elapsedMs=" + android.os.SystemClock.elapsedRealtime()
                    + " pid=" + android.os.Process.myPid() + " build=" + buildLabel() + " point=" + point
                    + " connected=" + (network != null && network.isConnected())
                    + " type=" + (network == null ? "none" : network.getTypeName()));
            }
        } catch (Exception ignored) { }
    }
    private String buildLabel() {
        return getApplicationInfo().loadLabel(getPackageManager()).toString();
    }
    private String exitReasons() {
        if (Build.VERSION.SDK_INT < 30) return "Historical exit reasons require Android 11+.\n";
        StringBuilder out = new StringBuilder("Reason codes: 2=SIGNALED, 3=LOW_MEMORY, 4=CRASH, 5=CRASH_NATIVE, 6=ANR\n");
        try {
            ActivityManager manager = (ActivityManager)getSystemService(ACTIVITY_SERVICE);
            for (ApplicationExitInfo info : manager.getHistoricalProcessExitReasons(getPackageName(), 0, 8)) {
                out.append("time=").append(info.getTimestamp()).append(" pid=").append(info.getPid())
                    .append(" reason=").append(info.getReason()).append(" status=").append(info.getStatus())
                    .append(" pssKB=").append(info.getPss()).append(" rssKB=").append(info.getRss())
                    .append(" description=").append(info.getDescription()).append('\n');
            }
        } catch (Exception error) { out.append("Unavailable: ").append(error.getClass().getSimpleName()).append('\n'); }
        return out.toString();
    }
    @Override public void onCreate(Bundle saved) {
        try {
            slots=new CastleSlots(new File(getApplicationInfo().dataDir),new File(getNoBackupFilesDir(),"castle-slots"));
            new File(getFilesDir(),"castle-settings-request.txt").delete();
        } catch(Exception error) { throw new IllegalStateException("Castle settings startup failed",error); }
        startupMark("before_AppActivity_onCreate");
        super.onCreate(saved);
        try { if(slots.test()){
            android.widget.TextView badge=new android.widget.TextView(this);badge.setText("TEST · 独立测试存档");badge.setTextColor(0xffffff00);badge.setBackgroundColor(0xbb000000);
            android.widget.FrameLayout.LayoutParams p=new android.widget.FrameLayout.LayoutParams(-2,-2,android.view.Gravity.TOP|android.view.Gravity.CENTER_HORIZONTAL);
            badge.setPadding(8,2,8,2);addContentView(badge,p);
        }}catch(IOException e){throw new IllegalStateException(e);}
        startupMark("after_AppActivity_onCreate");
        final Thread.UncaughtExceptionHandler previous = Thread.getDefaultUncaughtExceptionHandler();
        final File crash = new File(getFilesDir(), "castle_java_crash.txt");
        Thread.setDefaultUncaughtExceptionHandler((thread, error) -> {
            try {
                if (crash.length() > 262144) crash.renameTo(new File(getFilesDir(), "castle_java_crash.txt.previous"));
                try (PrintWriter out = new PrintWriter(new FileOutputStream(crash, true))) {
                    out.println(new Date() + " thread=" + thread.getName());
                    error.printStackTrace(out);
                }
            } catch (Throwable ignored) { }
            if (previous != null) previous.uncaughtException(thread, error);
            else { android.os.Process.killProcess(android.os.Process.myPid()); System.exit(1); }
        });
    }
    @Override public boolean dispatchKeyEvent(KeyEvent event) {
        if (event.getKeyCode() == KeyEvent.KEYCODE_VOLUME_DOWN) {
            if (event.getAction() == KeyEvent.ACTION_UP) {
                boolean consumed = volumeHeld; volumeHeld = false;
                if (consumed) return true;
            } else if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() >= 5) {
                if (!volumeHeld && !dialogOpen) { volumeHeld = true; showLogDialog(); }
                return true;
            }
        }
        return super.dispatchKeyEvent(event);
    }
    private void showLogDialog() {
        dialogOpen = true;
        new AlertDialog.Builder(this).setTitle("诊断日志 / Diagnostics")
            .setMessage("导出本机运行与崩溃日志。请选择 Download 等方便找到的位置，再将 ZIP 发给调试者。不会导出游戏存档或个人简介。")
            .setPositiveButton("导出日志 / Export", (dialog, which) -> {
                Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT);
                intent.addCategory(Intent.CATEGORY_OPENABLE);
                intent.setType("application/zip");
                intent.putExtra(Intent.EXTRA_TITLE, "SAOMD-" + buildLabel() + "-logs-" + new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).format(new Date()) + ".zip");
                try { startActivityForResult(intent, EXPORT); }
                catch (Exception error) { Toast.makeText(this, "Cannot open save picker: " + error.getClass().getSimpleName(), Toast.LENGTH_LONG).show(); }
            }).setNegativeButton("取消 / Cancel", null)
            .setOnDismissListener(dialog -> dialogOpen = false).show();
    }
    @Override public void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (request != EXPORT || result != RESULT_OK || data == null || data.getData() == null) return;
        final android.net.Uri uri = data.getData();
        new Thread(() -> {
            String message;
            try (OutputStream stream = getContentResolver().openOutputStream(uri, "w")) {
                if (stream == null) throw new IOException("No output stream");
                try (ZipOutputStream zip = new ZipOutputStream(stream)) {
                    addText(zip, "device.txt", "Build=" + buildLabel() + "\nAndroid=" + Build.VERSION.RELEASE + " SDK=" + Build.VERSION.SDK_INT + "\nModel=" + Build.MANUFACTURER + " " + Build.MODEL + "\nABI=" + Arrays.toString(Build.SUPPORTED_ABIS) + "\nExport=" + new Date() + "\nNative reports are register snapshots, not guaranteed full backtraces.\n");
                    addText(zip, "process_exit_reasons.txt", exitReasons());
                    addText(zip, "test-slot.txt", "slot="+(slots.test()?"test":"formal")+"\nSynthetic checkpoints must not be treated as real clears.\n");
                    String[] names = {"castle_trace.txt", "castle_trace.txt.previous", "castle_native_crash.txt", "castle_native_crash.txt.previous", "castle_java_crash.txt", "castle_java_crash.txt.previous", "startup_timing.txt", "startup_timing.txt.previous"};
                    for (String name : names) addFile(zip, new File(getFilesDir(), name), "internal/" + name);
                    File external = getExternalFilesDir(null);
                    if (external != null) for (String name : names) addFile(zip, new File(external, name), "external/" + name);
                }
                message = "日志已保存 / Logs saved";
            } catch (Exception error) { message = "Export failed: " + error.getClass().getSimpleName(); }
            final String text = message;
            runOnUiThread(() -> Toast.makeText(this, text, Toast.LENGTH_LONG).show());
        }, "log-export").start();
    }
    private static void addText(ZipOutputStream zip, String name, String text) throws IOException {
        zip.putNextEntry(new ZipEntry(name)); zip.write(text.getBytes("UTF-8")); zip.closeEntry();
    }
    private static void addFile(ZipOutputStream zip, File file, String name) throws IOException {
        if (!file.isFile()) return;
        zip.putNextEntry(new ZipEntry(name));
        try (InputStream in = new FileInputStream(file)) {
            byte[] buffer = new byte[8192]; int n, remaining = 2 * 1024 * 1024;
            while (remaining > 0 && (n = in.read(buffer, 0, Math.min(remaining, buffer.length))) != -1) { zip.write(buffer, 0, n); remaining -= n; }
        }
        zip.closeEntry();
    }
}
