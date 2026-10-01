package org.cocos2dx.cpp;

import android.content.Context;
import java.io.File;
import java.io.IOException;

/** Finish save-slot transactions before providers, preferences and native game startup. */
public class CastleSlotsStartApplication extends android.support.multidex.MultiDexApplication {
    @Override protected void attachBaseContext(Context base) {
        try {
            String process=CastleSlots.read(new File("/proc/self/cmdline"));
            int end=process.indexOf('\0');if(end>=0)process=process.substring(0,end);
            if(process.equals(base.getPackageName())){
                CastleSlots slots=new CastleSlots(new File(base.getApplicationInfo().dataDir),new File(base.getNoBackupFilesDir(),"castle-slots"));
                slots.apply();
            }
        }catch(IOException error){throw new IllegalStateException("Castle slot recovery stopped; save directories retained",error);}
        super.attachBaseContext(base);
    }
}
