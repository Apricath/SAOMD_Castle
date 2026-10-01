import org.cocos2dx.cpp.CastleSlots;
import java.io.*;
public class CastleSlotsTest {
 static void equal(String a,String b){if(!a.equals(b))throw new AssertionError(a+" != "+b);}
 static void truth(boolean b){if(!b)throw new AssertionError();}
 public static void main(String[] args)throws Exception{
  File root=new File(args[0]);root.mkdirs();File control=new File(root,"no_backup/slots");
  CastleSlots s=new CastleSlots(root,control);
  for(String d:new String[]{"files","shared_prefs","databases"})CastleSlots.write(new File(root,d+"/save"),"formal-"+d);
  CastleSlots.write(new File(root,"files/castle-r4-state.bin"),"formal-progress");
  s.apply();truth(!s.test());s.queue("preset 485601 4856044 0");s.apply();truth(s.test());
  equal(CastleSlots.read(new File(root,"files/castle-test-preset.txt")),"485601 4856044 0");
  for(String d:new String[]{"files","shared_prefs","databases"}){
   equal(CastleSlots.read(new File(root,d+"/save")),"formal-"+d);
   CastleSlots.write(new File(root,d+"/save"),"test-"+d);
  }
  CastleSlots.write(new File(root,"files/castle-r4-state.bin"),"test-progress");
  s.queue("snapshot");s.apply();CastleSlots.write(new File(root,"files/castle-r4-state.bin"),"later");
  s.queue("restore");s.apply();equal(CastleSlots.read(new File(root,"files/castle-r4-state.bin")),"test-progress");
  s.queue("formal");s.apply();truth(!s.test());
  equal(CastleSlots.read(new File(root,"files/castle-r4-state.bin")),"formal-progress");
  for(String d:new String[]{"files","shared_prefs","databases"})equal(CastleSlots.read(new File(root,d+"/save")),"formal-"+d);
  // Simulate a process death after parking files, before activating test files.
  CastleSlots.write(new File(control,"switch"),"formal test");
  File parked=new File(control,"formal/files");parked.getParentFile().mkdirs();
  truth(new File(root,"files").renameTo(parked));
  s.apply();truth(s.test());
  for(String d:new String[]{"files","shared_prefs","databases"})equal(CastleSlots.read(new File(root,d+"/save")),"test-"+d);
  // Simulate a death after directory moves and mode commit, before journal removal.
  CastleSlots.write(new File(control,"switch"),"formal test");s.apply();truth(s.test());
  s.queue("formal");s.apply();equal(CastleSlots.read(new File(root,"files/castle-r4-state.bin")),"formal-progress");
  s.queue("reset 485601");s.apply();truth(!s.test());
  equal(CastleSlots.read(new File(root,"files/castle-menu-action.txt")),"reset 485601");
  equal(CastleSlots.read(new File(root,"files/castle-r4-state.bin")),"formal-progress");
  truth(new File(root,"files/castle-menu-action.txt").delete());
  s.queue("test");s.apply();truth(s.test());
  s.queue("replay 485601 4856044");s.apply();truth(s.test());
  equal(CastleSlots.read(new File(root,"files/castle-menu-action.txt")),"replay 485601 4856044");
  s.queue("formal");s.apply();truth(!s.test());
  truth(!new File(root,"files/castle-menu-action.txt").exists());
  equal(CastleSlots.read(new File(root,"files/castle-r4-state.bin")),"formal-progress");
  CastleSlots.write(new File(root,"files/slay-castle-v3.bin"),"formal-run-A-checkpoint-3");
  s.queue("slaytest");s.apply();truth(s.test());
  equal(CastleSlots.read(new File(root,"files/slay-test-origin-v4.bin")),"formal-run-A-checkpoint-3");
  CastleSlots.write(new File(root,"files/slay-castle-v3.bin"),"test-death-reward");
  s.queue("formal");s.apply();truth(!s.test());
  equal(CastleSlots.read(new File(root,"files/slay-castle-v3.bin")),"formal-run-A-checkpoint-3");
  truth(!new File(root,"files/slay-test-origin-v4.bin").exists());
  CastleSlots.write(new File(root,"files/slay-castle-v3.bin"),"formal-run-B-checkpoint-8");
  s.queue("slaytest");s.apply();
  equal(CastleSlots.read(new File(root,"files/slay-castle-v3.bin")),"formal-run-B-checkpoint-8");
  equal(CastleSlots.read(new File(root,"files/slay-test-origin-v4.bin")),"formal-run-B-checkpoint-8");
  s.queue("preset 990101 9901030 0");boolean blocked=false;
  try{s.apply();}catch(IOException expected){blocked=true;}truth(blocked);
  s.queue("formal");s.apply();
  equal(CastleSlots.read(new File(root,"files/slay-castle-v3.bin")),"formal-run-B-checkpoint-8");
  System.out.println("PASS: three-slot isolation, fresh Slay checkpoint clone, jump rejection, snapshots and interrupted switch recovery");
 }
}
