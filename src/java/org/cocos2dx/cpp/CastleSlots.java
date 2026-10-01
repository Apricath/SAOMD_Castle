package org.cocos2dx.cpp;

import java.io.*;
import java.nio.charset.StandardCharsets;

/** Slot changes run before native startup. Snapshot copies an atomic save only. */
public final class CastleSlots {
    private final File root, control;
    private static final String[] DIRS = {"files", "shared_prefs", "databases"};
    public CastleSlots(File root, File control) { this.root=root; this.control=control; control.mkdirs(); }
    public static String read(File f) throws IOException {
        if (!f.exists()) return "";
        try (InputStream in=new FileInputStream(f); ByteArrayOutputStream out=new ByteArrayOutputStream()) {
            byte[] b=new byte[8192]; int n; while((n=in.read(b))!=-1)out.write(b,0,n);
            return new String(out.toByteArray(),StandardCharsets.UTF_8);
        }
    }
    public static void write(File f,String text) throws IOException {
        f.getParentFile().mkdirs(); File t=new File(f.getPath()+".tmp");
        try(FileOutputStream out=new FileOutputStream(t)){out.write(text.getBytes(StandardCharsets.UTF_8));out.getFD().sync();}
        move(t,f);
    }
    private static void move(File a,File b) throws IOException {
        b.getParentFile().mkdirs(); if(a.renameTo(b))return;
        // Windows host tests need an atomic replace primitive. Android's
        // same-filesystem rename already replaces files; no API26 dependency.
        if(System.getProperty("os.name","").startsWith("Windows")){
            try{
                Class<?> path=Class.forName("java.nio.file.Path"), option=Class.forName("java.nio.file.CopyOption");
                Class<?> standard=Class.forName("java.nio.file.StandardCopyOption");
                Object options=java.lang.reflect.Array.newInstance(option,2);
                java.lang.reflect.Array.set(options,0,standard.getField("ATOMIC_MOVE").get(null));
                java.lang.reflect.Array.set(options,1,standard.getField("REPLACE_EXISTING").get(null));
                Object pa=File.class.getMethod("toPath").invoke(a),pb=File.class.getMethod("toPath").invoke(b);
                Class.forName("java.nio.file.Files").getMethod("move",path,path,options.getClass()).invoke(null,pa,pb,options);return;
            }catch(Exception error){throw new IOException("Atomic host move failed",error);}
        }
        throw new IOException("Cannot move "+a.getName());
    }
    private static void remove(File f) throws IOException {
        if(f.isDirectory()){File[] children=f.listFiles();if(children==null)throw new IOException("List failed");for(File c:children)remove(c);}
        if(f.exists()&&!f.delete())throw new IOException("Delete failed: "+f.getName());
    }
    private static void copy(File a,File b) throws IOException {
        if(a.isDirectory()){
            if(!b.mkdirs()&&!b.isDirectory())throw new IOException("mkdir failed");
            File[] children=a.listFiles();if(children==null)throw new IOException("List failed");
            for(File c:children)copy(c,new File(b,c.getName()));
        }else{
            b.getParentFile().mkdirs();try(InputStream in=new FileInputStream(a);FileOutputStream out=new FileOutputStream(b)){
                byte[] bytes=new byte[65536];int n;while((n=in.read(bytes))!=-1)out.write(bytes,0,n);out.getFD().sync();
            }
        }
    }
    private String mode() throws IOException {String value=read(new File(control,"mode"));return value.isEmpty()?"formal":value;}
    public boolean test() throws IOException {return !mode().equals("formal");}
    public void queue(String command) throws IOException {write(new File(control,"command"),command);}
    public void snapshot() throws IOException {
        if(mode().equals("slaytest"))throw new IOException("Slay tests are bound to the cloned checkpoint");
        if(!test())throw new IOException("Test slot required");
        File src=new File(root,"files/castle-r4-state.bin");
        if(!src.isFile())throw new IOException("No Castle save yet");
        // Native saves by atomic rename; an opened file is a complete generation.
        File tmp=new File(control,"snapshot.tmp");copy(src,tmp);move(tmp,new File(control,"snapshot.bin"));
    }
    private File parked(String mode,String dir){return new File(control,mode+"/"+dir);}
    private void switchTo(String target) throws IOException {
        File journal=new File(control,"switch");String old=mode();
        String state=read(journal);
        if(state.isEmpty()){
            if(old.equals(target))return;
            if(target.equals("slaytest")){
                if(!old.equals("formal"))throw new IOException("Return to formal save before cloning Slay");
                File save=new File(root,"files/slay-castle-v3.bin");
                if(!save.isFile())throw new IOException("Open Slay the Castle before making a test copy");
                File draft=new File(control,"slaytest-draft");remove(draft);draft.mkdirs();
                for(String dir:DIRS){File a=new File(root,dir),b=new File(draft,dir);if(a.exists())copy(a,b);else b.mkdirs();}
                copy(save,new File(draft,"files/slay-test-origin-v4.bin"));
                File dest=new File(control,"slaytest");remove(dest);move(draft,dest);
            }
            // Prepare the test copy before moving any formal directories.
            if(target.equals("test")&&!new File(control,"test-ready").exists()){
                File draft=new File(control,"test-draft");remove(draft);draft.mkdirs();
                for(String dir:DIRS){File a=new File(root,dir),b=new File(draft,dir);if(a.exists())copy(a,b);else b.mkdirs();}
                File dest=new File(control,"test");remove(dest);move(draft,dest);write(new File(control,"test-ready"),"1");
            }
            state=old+" "+target;write(journal,state);
        }
        String[] pair=state.split(" ");old=pair[0];target=pair[1];
        for(String dir:DIRS){
            File active=new File(root,dir),from=parked(old,dir),to=parked(target,dir);
            // Source parking directory is also a durable per-directory phase marker.
            if(!from.exists()) { if(!active.exists())active.mkdirs();move(active,from); }
            if(to.exists()){if(active.exists())throw new IOException("Ambiguous slot "+dir);move(to,active);}
            else if(!active.exists())throw new IOException("Missing slot "+dir);
        }
        write(new File(control,"mode"),target);if(!journal.delete())throw new IOException("Journal delete failed");
    }
    public void apply() throws IOException {
        if(new File(control,"switch").exists())switchTo("");
        String cmd=read(new File(control,"command"));
        if(cmd.equals("formal"))switchTo("formal");
        else if(cmd.equals("slaytest"))switchTo("slaytest");
        else if(cmd.equals("test")||cmd.startsWith("preset ")){
            if(mode().equals("slaytest")||cmd.startsWith("preset 990101 "))throw new IOException("Slay cannot jump checkpoints");
            switchTo("test");
            if(cmd.startsWith("preset "))write(new File(root,"files/castle-test-preset.txt"),cmd.substring(7));
        } else if(cmd.matches("reset [0-9]+")||cmd.matches("replay [0-9]+ [0-9]+")){
            // Stay in the active slot. Native applies this before building UI.
            write(new File(root,"files/castle-menu-action.txt"),cmd);
        } else if(cmd.equals("snapshot")){
            snapshot();
        } else if(cmd.equals("restore")){
            if(mode().equals("slaytest"))throw new IOException("Slay cannot restore another checkpoint");
            if(!test()||!new File(control,"snapshot.bin").isFile())throw new IOException("No test snapshot");
            File tmp=new File(root,"files/castle-r4-state.bin.tmp");copy(new File(control,"snapshot.bin"),tmp);move(tmp,new File(root,"files/castle-r4-state.bin"));
        } else if(!cmd.isEmpty())throw new IOException("Unknown test command");
        File mark=new File(root,"files/castle-test-mode");
        if(test())write(mark,"TEST SLOT");else if(mark.exists()&&!mark.delete())throw new IOException("Mode marker");
        File command=new File(control,"command");if(command.exists()&&!command.delete())throw new IOException("Command delete failed");
    }
}
