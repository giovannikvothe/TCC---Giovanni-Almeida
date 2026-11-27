package lab;

import com.android.uiautomator.core.Configurator;
import com.android.uiautomator.testrunner.UiAutomatorTestCase;

/** Captura pontual sem esperar o contador de um segundo ficar ocioso. */
public class UiDump extends UiAutomatorTestCase {
    public void testDump() throws Exception {
        Configurator.getInstance().setWaitForIdleTimeout(0);
        getUiDevice().getDisplayWidth();
        Thread.sleep(1000);
        new java.io.File("/data/local/tmp/local/tmp").mkdirs();
        getUiDevice().dumpWindowHierarchy("tcc-ui-fast.xml");
        assertTrue("Novo XML nao foi gravado", new java.io.File("/data/local/tmp/local/tmp/tcc-ui-fast.xml").isFile());
    }
}
