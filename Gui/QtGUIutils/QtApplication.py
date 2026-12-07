from PyQt5.QtCore import Qt, pyqtSignal, QSize, QThread, QTimer, QThread
from PyQt5 import QtCore
from PyQt5.QtGui import QFont, QPixmap, QPalette, QImage, QColor
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QStyleFactory,
    QHBoxLayout,
    QWidget,
    QMessageBox,
)

from Gui.QtGUIutils.QtThermalTestWindow import ThermalTestWindow
from Gui.QtGUIutils.QtThermalModulesWindow import ThermalModulesWindow



import sys
import os
import time
import traceback
import pyvisa
import requests
from felis.felis_helpers import get_accountInfo

from Gui.QtGUIutils.Loading import LoadingWheel, LoadingThread

import Gui.siteSettings as site_settings
from Gui.siteSettings import UI_testing
from Gui.GUIutils.FirmwareUtil import fwStatusParser, FwStatusCheck
from Gui.QtGUIutils.QtRunWindow import QtRunWindow
from Gui.QtGUIutils.LaudaApp import LaudaWidget
from Gui.QtGUIutils.PeltierCoolingApp import Peltier
from Gui.QtGUIutils.TessieCoolingApp import Tessie
from Gui.QtGUIutils.QtFwCheckWindow import QtFwCheckWindow
from Gui.QtGUIutils.QtFwStatusWindow import QtFwStatusWindow
from Gui.QtGUIutils.QtSummaryWindow import QtSummaryWindow
from Gui.QtGUIutils.QtStartWindow import QtStartWindow
from Gui.QtGUIutils.QtInstallationWindow import QtInstallationWindow
from Gui.python.InstallationModel import module_id
from Gui.QtGUIutils.QtuDTCDialog import QtuDTCDialog
from Gui.python.Firmware import QtBeBoard
from Gui.python.ArduinoWidget import ArduinoWidget
from Gui.python.SimplifiedMainWidget import SimplifiedMainWidget
from Gui.python.CustomizedWidget import module_registry_client
from Gui.python.thermal_chamber import F4TTemperatureChamber

from icicle.icicle.instrument_cluster import InstrumentCluster

from Gui.python.logging_config import get_logger
logger = get_logger(__name__)

class QtApplication(QWidget):
    globalStop = pyqtSignal()
    errorMessageBoxSignal = pyqtSignal(str)
    openRunWindowSignal = pyqtSignal(object, object, dict)

    def __init__(self, dimension):
        super(QtApplication, self).__init__()
        self.mainLayout = QGridLayout()
        self.setLayout(self.mainLayout)


        self.ProcessingTest = False
        self.expertMode = False
        self.ActiveFC7s = {}
        self.module_in_use = None
        self.install_context = None
        self.InstallWindow = None
        self.instruments = None

        self.relay = False
        self.multimeter = False

        self.FwDict = {}
        self.FwStatusVerboseDict = {}
        self.FPGAConfigDict = {}
        self.LogList = {}
        self.PYTHON_VERSION = str(sys.version).split(" ")[0]
        self.dimension = dimension
        self.available_visa_resources = pyvisa.ResourceManager("@py").list_resources()
        self.ui_testing = UI_testing

        self.chamber = None
        self.chamber_busy = False
        self.thread = None

        self.desired_devices = {"hv": 1, "lv": 1, "relay": 0, "multimeter": 0}
        self.connected_device_information = {
            "hv_resource": None,
            "hv": None,
            "lv_resource": None,
            "lv": None,
            "relay_board_resource": None,
            "relay_board": None,
            "multimeter_resource": None,
            "multimeter": None,
        }
        logger.warning("Initialized variables for QtApplication")
        logger.debug("Initialized variables for QtApplication")

        self.setLoginUI()
        self.initLog()
        self.createLogin()

        self.errorMessageBoxSignal.connect(
            lambda message: QMessageBox.information(
                None,
                "Error",
                message,
                QMessageBox.Ok,
            )
        )

        self.openRunWindowSignal.connect(self.openRunWindowGUI)

    def openRunWindowGUI(self, info, firmwareDescription, txt_files):
        self.RunNewTest = QtRunWindow(
            self, info, firmwareDescription, txt_files
        )

    def setLoginUI(self):
        self.setGeometry(300, 300, 400, 500)
        self.setWindowTitle("IT Module GUI")

        if (
            sys.platform.startswith("linux")
            or sys.platform.startswith("win")
            or sys.platform.startswith("darwin")
        ):
            # Check if use_custom_theme is defined
            try:
                site_settings.use_custom_theme
            except AttributeError:
                site_settings.use_custom_theme = False

            # If the Assets directory is not bound, then you can't use a custom theme
            if not os.path.isdir("Assets"):
                logger.info(
                    "The Assets directory is not bound, cannot use custom themes,"
                    "default theme will be used."
                )
                site_settings.use_custom_theme = False

            if site_settings.use_custom_theme:
                # Check if Assets directory exists/is bound
                logger.debug("The Assets directory is bound correctly")
                try:
                    with open(
                        os.path.realpath(f"Assets/{site_settings.theme}"), "r"
                    ) as f:
                        style_sheet = f.read()

                # If theme variable is not defined then use default theme
                except AttributeError:
                    logger.info("Using default theme")
                    with open(os.path.realpath("Assets/ElegantDark.qss"), "r") as f:
                        style_sheet = f.read()

                # If there is a typo or user attempts to use theme that is not defined, set default theme
                except FileNotFoundError:
                    logger.warning(
                        "Theme file not found, please confirm theme is in the Gui/Assets directory"
                    )
                    with open(os.path.realpath("Assets/ElegantDark.qss"), "r") as f:
                        style_sheet = f.read()
                finally:
                    logger.debug("Setting StyleSheetPropagation")
                    QApplication.setAttribute(
                        Qt.AA_UseStyleSheetPropagationInWidgetStyles
                    )
                    QApplication.instance().setStyleSheet(style_sheet)

            # If Assets directory is not bound (ie. someone has not edited their
            # run_docker script) then manually set theme to dark mode.
            else:
                logger.info("Using default theme")
                darkPalette = QPalette()
                darkPalette.setColor(QPalette.Window, QColor(53, 53, 53))
                darkPalette.setColor(QPalette.WindowText, Qt.white)
                darkPalette.setColor(QPalette.Base, QColor(25, 25, 25))
                darkPalette.setColor(QPalette.AlternateBase, QColor(53, 53, 53))
                darkPalette.setColor(QPalette.ToolTipBase, Qt.darkGray)
                darkPalette.setColor(QPalette.ToolTipText, Qt.white)
                darkPalette.setColor(QPalette.Text, Qt.white)
                darkPalette.setColor(QPalette.Button, QColor(53, 53, 53))
                darkPalette.setColor(QPalette.ButtonText, Qt.white)
                darkPalette.setColor(QPalette.BrightText, Qt.red)
                darkPalette.setColor(QPalette.Link, QColor(42, 130, 218))
                darkPalette.setColor(QPalette.Highlight, QColor(42, 130, 218))
                darkPalette.setColor(QPalette.HighlightedText, Qt.black)

                darkPalette.setColor(QPalette.Disabled, QPalette.Window, Qt.lightGray)
                darkPalette.setColor(QPalette.Disabled, QPalette.WindowText, Qt.gray)
                darkPalette.setColor(QPalette.Disabled, QPalette.Base, Qt.darkGray)
                darkPalette.setColor(
                    QPalette.Disabled, QPalette.ToolTipBase, Qt.darkGray
                )
                darkPalette.setColor(QPalette.Disabled, QPalette.ToolTipText, Qt.white)
                darkPalette.setColor(QPalette.Disabled, QPalette.Text, Qt.gray)
                darkPalette.setColor(
                    QPalette.Disabled, QPalette.Button, QColor(73, 73, 73)
                )
                darkPalette.setColor(
                    QPalette.Disabled, QPalette.ButtonText, Qt.lightGray
                )
                darkPalette.setColor(
                    QPalette.Disabled, QPalette.BrightText, Qt.lightGray
                )
                darkPalette.setColor(
                    QPalette.Disabled, QPalette.Highlight, Qt.lightGray
                )
                darkPalette.setColor(
                    QPalette.Disabled, QPalette.HighlightedText, Qt.gray
                )

                QApplication.setStyle(QStyleFactory.create("Fusion"))
                QApplication.setPalette(darkPalette)
        else:
            print("This GUI supports Win/Linux/MacOS only")
        self.show()

    def initLog(self):
        for index, firmwareName in enumerate(site_settings.FC7List.keys()):
            LogFileName = "{0}/Gui/.{1}.log".format(
                os.environ.get("GUI_dir"), firmwareName
            )
            try:
                logFile = open(LogFileName, "w")
                self.LogList[index] = LogFileName
                logFile.close()
            except OSError:
                QMessageBox(
                    None, "Error", "Can not create log files: {}".format(LogFileName)
                )
                logger.error(traceback.format_exc())

    ###############################################################
    ##  Login page and related functions
    ###############################################################
    def createLogin(self):
        self.LoginGroupBox = QGroupBox("")
        self.LoginGroupBox.setCheckable(False)

        TitleLabel = QLabel('<font size="12"> IT Module Testing GUI </font>')
        TitleLabel.setFont(QFont("Courier"))
        TitleLabel.setMaximumHeight(40)

        UsernameLabel = QLabel("Username:")
        self.UsernameEdit = QLineEdit("")
        self.UsernameEdit.setEchoMode(QLineEdit.Normal)
        self.UsernameEdit.setPlaceholderText("Your username")
        self.UsernameEdit.setMinimumWidth(220)
        self.UsernameEdit.setMaximumWidth(260)
        self.UsernameEdit.setMaximumHeight(30)

        PasswordLabel = QLabel("Password:")
        self.PasswordEdit = QLineEdit("")
        self.PasswordEdit.setEchoMode(QLineEdit.Password)
        self.PasswordEdit.setPlaceholderText("Your password")
        self.PasswordEdit.setMinimumWidth(220)
        self.PasswordEdit.setMaximumWidth(260)
        self.PasswordEdit.setMaximumHeight(30)

        HostLabel = QLabel("HostName:")

        if not self.expertMode:
            self.HostName = QComboBox()
            HostLabel.setBuddy(self.HostName)
        else:
            HostLabel.setText("HostIPAddr")
            self.HostEdit = QLineEdit("128.146.38.1")
            self.HostEdit.setEchoMode(QLineEdit.Normal)
            self.HostEdit.setMinimumWidth(220)
            self.HostEdit.setMaximumWidth(260)
            self.HostEdit.setMaximumHeight(30)

        if not self.expertMode:
            self.DatabaseCombo = QComboBox()
            self.DBNames = self.HostName.currentText() + ".All_list"
            self.DatabaseCombo.addItem(self.DBNames)
            self.DatabaseCombo.setCurrentIndex(0)
        else:
            self.DatabaseEdit = QLineEdit("SampleDB")
            self.DatabaseEdit.setEchoMode(QLineEdit.Normal)
            self.DatabaseEdit.setMinimumWidth(220)
            self.DatabaseEdit.setMaximumWidth(260)
            self.DatabaseEdit.setMaximumHeight(30)

        self.disableCheckBox = QCheckBox("&Do not connect to DB")
        self.disableCheckBox.setMaximumHeight(30)
        if self.expertMode:
            self.disableCheckBox.toggled.connect(self.HostEdit.setDisabled)
            self.disableCheckBox.toggled.connect(self.DatabaseEdit.setDisabled)
        else:
            self.disableCheckBox.toggled.connect(self.HostName.setDisabled)
            self.disableCheckBox.toggled.connect(self.DatabaseCombo.setDisabled)

        self.forcePurdueCheckBox = QCheckBox("Use Purdue database only (skip CMS registry JSON)")
        self.forcePurdueCheckBox.setMaximumHeight(30)
        self.forcePurdueCheckBox.setChecked(module_registry_client.force_purdue)

        self.manualPowerCheckBox = QCheckBox(
            "Manual power control (I will set LV, HV and cooling myself)"
        )
        self.manualPowerCheckBox.setMaximumHeight(30)
        self.manualPowerCheckBox.setToolTip(
            "The GUI will not connect to or control the power supplies or coldbox.\n"
            "Only single tests that don't ramp LV or HV (no IVCurve, SLDOScan or\n"
            "TrimbitScan) can be run. Requires an expert login."
        )
        self.manualPowerCheckBox.setChecked(site_settings.manual_powersupply_control)
        if UI_testing:
            self.manualPowerCheckBox.setChecked(True)
            self.manualPowerCheckBox.setDisabled(True)

        button_login = QPushButton("&Login")
        button_login.setDefault(True)
        button_login.clicked.connect(self.checkLogin)

        layout = QGridLayout()
        layout.setSpacing(20)
        layout.addWidget(TitleLabel, 0, 1, 1, 3, Qt.AlignCenter)
        layout.addWidget(UsernameLabel, 1, 1, 1, 1, Qt.AlignRight)
        layout.addWidget(self.UsernameEdit, 1, 2, 1, 2)
        layout.addWidget(PasswordLabel, 2, 1, 1, 1, Qt.AlignRight)
        layout.addWidget(self.PasswordEdit, 2, 2, 1, 2)
        layout.addWidget(self.forcePurdueCheckBox, 3, 2, 1, 2)
        layout.addWidget(self.manualPowerCheckBox, 4, 2, 1, 2)

        layout.addWidget(button_login, 6, 1, 1, 3)
        layout.setRowMinimumHeight(6, 50)

        layout.setColumnStretch(0, 1)
        layout.setColumnStretch(1, 1)
        layout.setColumnStretch(2, 2)
        layout.setColumnStretch(3, 1)
        self.LoginGroupBox.setLayout(layout)

        self.LogoGroupBox = QGroupBox("")
        self.LogoGroupBox.setCheckable(False)
        self.LogoGroupBox.setMaximumHeight(100)

        self.LogoLayout = QHBoxLayout()
        OSULogoLabel = QLabel()
        OSUimage = QImage("icons/osuicon.jpg").scaled(
            QSize(200, 60), Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        OSUpixmap = QPixmap.fromImage(OSUimage)
        OSULogoLabel.setPixmap(OSUpixmap)
        CMSLogoLabel = QLabel()
        CMSimage = QImage("icons/cmsicon.png").scaled(
            QSize(200, 60), Qt.KeepAspectRatio, Qt.SmoothTransformation
        )
        CMSpixmap = QPixmap.fromImage(CMSimage)
        CMSLogoLabel.setPixmap(CMSpixmap)
        self.LogoLayout.addWidget(OSULogoLabel)
        self.LogoLayout.addStretch(1)
        logoTextLabel = QLabel("Ph2_ACF GUI")
        logoTextLabel.setFont(QFont("Arial", 16))
        self.LogoLayout.addWidget(logoTextLabel)
        self.LogoLayout.addStretch(1)
        self.LogoLayout.addWidget(CMSLogoLabel)

        self.LogoGroupBox.setLayout(self.LogoLayout)

        self.mainLayout.addWidget(self.LoginGroupBox, 0, 0)
        self.mainLayout.addWidget(self.LogoGroupBox, 2, 0)

    def switchMode(self):
        if self.expertMode:
            self.expertMode = False
        else:
            self.expertMode = True
        self.destroyLogin()
        self.setLoginUI()
        self.createLogin()

    def destroyLogin(self):
        self.LoginGroupBox.deleteLater()

    def checkLogin(self):
        module_registry_client.set_force_purdue(self.forcePurdueCheckBox.isChecked())
        # Applies for the whole session; every site_settings.manual_powersupply_control
        # check reads this module attribute.
        site_settings.manual_powersupply_control = (
            self.manualPowerCheckBox.isChecked() or UI_testing
        )
        if site_settings.manual_powersupply_control and self.instruments:
            # Drop any cluster left over from a previous session so this
            # session never drives the supplies. Their state is left untouched.
            logger.info("Manual power control selected: releasing instrument cluster")
            self.instruments = None
        expert_string = "_*"
        if self.UsernameEdit.text() not in ["local", "localexpert"]:
            print("Connecting to Panthera...")
            credentials = {
                "username": self.UsernameEdit.text()[0 : -(len(expert_string))]
                if self.UsernameEdit.text().endswith(expert_string)
                else self.UsernameEdit.text(),
                "userpass": self.PasswordEdit.text(),
            }

            status, message, data = get_accountInfo(*credentials.values())
            if not status:
                msg = QMessageBox()
                msg.information(None, "Error", message, QMessageBox.Ok)
                return

            self.username = credentials["username"]
            self.password = credentials["userpass"]
            self.operator_name_first = data["name_first"]
            self.operator_name = data["name_first"] + " " + data["name_last"]
            self.panthera_connected = True
            self.purdue_connected = self.checkDatabaseConnection()

            if (
                data["privilege"] in ["Leader", "Conductor", "Admin", "Shifter"]
                or self.operator_name == "Daniel Ziabicki"
            ):  # FIXME 'Shifter' needs to be removed from this list once the TEPX and TBPX databases exist.
                if self.UsernameEdit.text().endswith("_*"):
                    self.expertMode = False
                else:
                    self.expertMode = True
            else:
                self.expertMode = False

            if not self.manualModeAllowed():
                return
            self.destroyLogin()
            if self.expertMode:
                logger.debug("Entering Expert GUI")
                self.createMain()
                self.checkFirmware()
            else:
                logger.debug("FwDict: {}".format(self.FwDict))
                logger.debug("Entering Simplified GUI")
                self.createSimplifiedMain()
        else:
            if self.UsernameEdit.text().split("_")[0] == "local":
                self.expertMode = False
            elif self.UsernameEdit.text().split("_")[0] == "localexpert":
                self.expertMode = True

            self.username = self.UsernameEdit.text().split("_")[0]
            self.password = ""
            self.operator_name = "Local User"
            self.operator_name_first = "Local User"
            self.panthera_connected = False
            self.purdue_connected = self.checkDatabaseConnection()

            if not self.manualModeAllowed():
                return
            self.destroyLogin()
            if self.expertMode:
                logger.debug("Entering Expert GUI")
                self.createMain()
                self.checkFirmware()
            else:
                logger.debug("FwDict: {}".format(self.FwDict))
                logger.debug("Entering Simplified GUI")
                self.createSimplifiedMain()

    def manualModeAllowed(self):
        """Manual power control only supports single tests, which are only
        available in the expert GUI."""
        if site_settings.manual_powersupply_control and not self.expertMode:
            QMessageBox.information(
                None,
                "Manual Power Control",
                "Manual power control is only available in the expert GUI, since it "
                "only supports single tests.\n\nLog in with an expert account or "
                "uncheck manual power control.",
                QMessageBox.Ok,
            )
            return False
        return True

    def checkDatabaseConnection(self):
        status = False
        message = ""
        if module_registry_client.force_purdue:
            message = "CMS database skipped (Purdue database forced)"
        else:
            try:
                response = requests.get("https://cms-it-modules-registry.web.cern.ch/", timeout=5)
                status = response.status_code == 200
                if status:
                    return True
                message = f"CMS server responded with status code {response.status_code}"
            except requests.RequestException as e:
                logger.warning(f"CMS database connection failed: {e}")
                message = f"CMS error: {e}"

        try:
            response = requests.get(
                "https://www.physics.purdue.edu/cmsfpix/Phase2_Test/w.php?sn=TEST",
                timeout=5,
            )
            status = response.status_code == 200
            if status:
                if not module_registry_client.force_purdue:
                    logger.warning("Using Purdue database fallback; CMS database unreachable")
                return True
            message = f"{message}; Purdue server responded with status code {response.status_code}"
        except requests.RequestException as e:
            logger.error(traceback.format_exc())
            message = f"{message}; Purdue error: {e}"
            status = False

        if not status:
            msg = QMessageBox()
            msg.information(
                None,
                "Error",
                f"There was an issue connecting to the CMS database and Purdue backup database, please check your internet connection.\nMessage: {message}",
                QMessageBox.Ok,
            )
        return status

    ###############################################################
    ##  Login page and related functions  (END)
    ###############################################################

    ###############################################################
    ##  Main page for non-expert
    ###############################################################
    def createSimplifiedMain(self):
        self.connect_devices()
        self.SimpleMain = SimplifiedMainWidget(self, self.dimension)
        self.SimpleMain.abort_signal.connect(self.GlobalStop)
        self.SimpleMain.close_signal.connect(self.close)
        self.mainLayout.addWidget(self.SimpleMain)
        self.setMinimumSize(500, 700)

    ###############################################################
    ##  Main page and related functions
    ###############################################################
    def create_status_label(self, text, is_connected):
        label = QLabel(f"{text}")
        status_label = QLabel("Connected" if is_connected else "Not Connected")
        status_label.setStyleSheet(f"color: {'green' if is_connected else 'red'}")
        return label, status_label

    def createMain(self):
        logger.debug("createMain method in QtApplication has been accessed")
        self.FirmwareStatus = QGroupBox("Hello, {}!".format(self.operator_name_first))
        self.FirmwareStatus.setDisabled(True)

        self.StatusList = [
            self.create_status_label("Panthera DB", self.panthera_connected),
        ]
        if self.ui_testing and not site_settings.FC7List:
            fw_name_label = QLabel("FC7 (UI only)")
            fw_status_label = QLabel("UI Only")
            fw_status_label.setStyleSheet("color: orange")
            self.StatusList.append([fw_name_label, fw_status_label])

        try:
            for firmwareName, ipaddress in site_settings.FC7List.items():
                FwNameLabel = QLabel()
                FwNameLabel.setText(firmwareName)
                FwStatusValue = QLabel()
                self.StatusList.append([FwNameLabel, FwStatusValue])
                self.FwStatusVerboseDict[str(firmwareName)] = {}
                BeBoard = QtBeBoard(
                    BeBoardID=str(len(self.FwDict)),
                    boardName=firmwareName,
                    ipAddress=ipaddress,
                )
                self.FwDict[firmwareName] = BeBoard
        except Exception as err:
            print("Failed to list the firmware: {}".format(repr(err)))
            logger.error(traceback.format_exc())
        logger.debug(f"Setup FC7s with the following FC7:\n{self.FwDict}")

        self.UseButtons = []

        StatusLayout = QGridLayout()

        for index, items in enumerate(self.StatusList):
            if index == 0:
                self.CheckButton = QPushButton("&Fw Check")
                self.CheckButton.clicked.connect(self.checkFirmware)
                if self.ui_testing:
                    self.CheckButton.setDisabled(True)
                    self.CheckButton.setToolTip("UI-only mode: firmware checks are disabled")
                StatusLayout.addWidget(self.CheckButton, index, 0, 1, 1)
                StatusLayout.addWidget(items[0], index, 1, 1, 1)
                StatusLayout.addWidget(items[1], index, 2, 1, 2)
            else:
                UseButton = QPushButton("&Use")
                UseButton.setDisabled(True)
                UseButton.toggle()
                UseButton.clicked.connect(
                    lambda state, x="{0}".format(index - 1): self.switchFw(x)
                )
                if self.PYTHON_VERSION.startswith(("3.6", "3.7", "3.9")):
                    UseButton.clicked.connect(self.update)
                if self.PYTHON_VERSION.startswith(("3.8")):
                    UseButton.clicked.connect(self.destroyMain)
                    UseButton.clicked.connect(self.createMain)
                    UseButton.clicked.connect(self.checkFirmware)
                UseButton.setCheckable(True)
                self.UseButtons.append(UseButton)
                if self.ui_testing:
                    UseButton.setText("UI Only")
                    UseButton.setDisabled(True)
                    items[1].setText("UI Only")
                    items[1].setStyleSheet("color: orange")
                StatusLayout.addWidget(UseButton, index, 0, 1, 1)
                StatusLayout.addWidget(items[0], index, 1, 1, 1)
                StatusLayout.addWidget(items[1], index, 2, 1, 2)
                FPGAConfigButton = QPushButton("&Change uDTC firmware")
                if self.expertMode is False:
                    FPGAConfigButton.setDisabled(True)
                    FPGAConfigButton.setToolTip(
                        "Enter expert mode to change uDTC firmware"
                    )
                logger.debug("Setup status of devices")
                FPGAConfigButton.clicked.connect(
                    lambda state, x="{0}".format(index - 1): self.setuDTCFw(x)
                )

                SolutionButton = QPushButton("&Firmware Status")
                SolutionButton.clicked.connect(
                    lambda state, x="{0}".format(index - 1): self.showCommentFw(x)
                )

                LogButton = QPushButton("&Log")
                LogButton.clicked.connect(
                    lambda state, x="{0}".format(index - 1): self.showLogFw(x)
                )

                logger.debug("Setup FC7 Buttons")
        if self.ActiveFC7s != {}:
            for index in self.ActiveFC7s.keys():
                self.occupyFw("{0}".format(index))

        self.FirmwareStatus.setLayout(StatusLayout)
        self.FirmwareStatus.setDisabled(False)

        self.UseDefaultGroup = QGroupBox()
        self.DefaultLayout = QHBoxLayout()
        self.DefaultButton = QPushButton("&Connect all devices")
        if site_settings.icicle_instrument_setup is None:
            self.DefaultButton.setEnabled(False)
        if self.ui_testing:
            self.DefaultButton.setEnabled(False)
            self.DefaultButton.setToolTip("UI-only mode: hardware connections are disabled")

        self.Wheel = LoadingWheel()

        self.DefaultButton.clicked.connect(self.connect_devices_starter)

        self.reset_devices = QPushButton("&Reconnect all devices")
        self.reset_devices.clicked.connect(self.reconnectDevices)
        self.default_checkbox = QCheckBox("Use Default Devices")
        self.default_checkbox.setChecked(True)

        self.DefaultLayout.addWidget(self.DefaultButton)
        self.Wheel.setVisible(False)
        self.DefaultLayout.addWidget(self.Wheel)
        self.DefaultLayout.addStretch(1)
        self.UseDefaultGroup.setLayout(self.DefaultLayout)

        logger.debug("About to setup HV and LV")

        self.HVPowerGroup = QGroupBox("HV Power")
        self.HVPowerGroup.setDisabled(False)
        self.HVPowerLayout = QGridLayout()
        self.HVPortLabel = QLabel()
        self.HVPortLabel.setText("HV Port:")
        self.HVPortName = QLabel()

        self.HVDeviceLabel = QLabel()
        self.HVDeviceLabel.setText("HV Device:")
        self.HVDeviceName = QLabel()

        if not site_settings.manual_powersupply_control:
            HVDevices = []
            for device_name, device in site_settings.icicle_instrument_setup[
                'instrument_dict'
            ].items():
                if "hv" in device_name:
                    HVDevices.append(device)
            HVPorts = []
            for device in HVDevices:
                HVPorts.append(device["resource"])
            self.HVDeviceName.setText(
                " | ".join([device["class"] for device in HVDevices])
            )
            self.HVPortName.setText(" | ".join(HVPorts))
        else:
            self.HVPortName.setText("")
            self.HVDeviceName.setText("Manual HV Control")
        if self.ui_testing:
            self.HVPortName.setText("")
            self.HVDeviceName.setText("UI Only")

        self.HVPowerStatusValue = QLabel()
        logger.debug("Setup HV")

        self.HVPowerLayout.addWidget(self.HVDeviceLabel, 0, 0, 1, 1)
        self.HVPowerLayout.addWidget(self.HVDeviceName, 0, 1, 1, 1)
        self.HVPowerLayout.addWidget(self.HVPortLabel, 1, 0, 1, 1)
        self.HVPowerLayout.addWidget(self.HVPortName, 1, 1, 1, 1)

        self.HVPowerGroup.setLayout(self.HVPowerLayout)

        logger.debug("Added HV widgets")

        self.LVPowerGroup = QGroupBox("LV Power")
        self.LVPowerGroup.setDisabled(False)
        self.LVPowerLayout = QGridLayout()
        self.LVPowerStatusLabel = QLabel()
        self.LVPortLabel = QLabel()
        self.LVPortLabel.setText("LV Port:")
        self.LVPortName = QLabel()

        logger.debug("Setup LV")
        self.LVDeviceLabel = QLabel()
        self.LVDeviceLabel.setText("LV Device:")
        self.LVDeviceName = QLabel()
        self.LVPowerStatusValue = QLabel()

        if not site_settings.manual_powersupply_control:
            LVDevices = []
            for device_name, device in site_settings.icicle_instrument_setup[
                "instrument_dict"
            ].items():
                if "lv" in device_name:
                    LVDevices.append(device)
            LVPorts = []
            for device in LVDevices:
                LVPorts.append(device["resource"])
            self.LVDeviceName.setText(
                " | ".join([device["class"] for device in LVDevices])
            )
            self.LVPortName.setText(" | ".join(LVPorts))
        else:
            self.LVPortName.setText("")
            self.LVDeviceName.setText("Manual LV Control")
        if self.ui_testing:
            self.LVPortName.setText("")
            self.LVDeviceName.setText("UI Only")

        self.LVPowerLayout.addWidget(self.LVDeviceLabel, 0, 0, 1, 1)
        self.LVPowerLayout.addWidget(self.LVDeviceName, 0, 1, 1, 1)
        self.LVPowerLayout.addWidget(
            self.LVPortLabel,
            1,
            0,
            1,
            1,
        )
        self.LVPowerLayout.addWidget(self.LVPortName, 1, 1, 1, 1)
        self.LVPowerGroup.setLayout(self.LVPowerLayout)
        logger.debug("setup LV and HV devices")

        if (
            "relay_board"
            in site_settings.icicle_instrument_setup["instrument_dict"].keys()
        ):
            self.relay = True

            self.relay_group = QGroupBox("Relay Box")
            self.relay_group.setDisabled(True)
            relay_layout = QGridLayout()
            self.relay_board_port_label = QLabel()
            self.relay_board_port_label.setText("Relay Port:")
            self.relay_board_port_name = QLabel()

            self.relay_device_label = QLabel()
            self.relay_device_label.setText("Relay Device:")
            self.relay_device_name = QLabel()

            if not site_settings.manual_powersupply_control:
                self.relay_device_name.setText(
                    "{0}".format(
                        site_settings.icicle_instrument_setup["instrument_dict"][
                            "relay_board"
                        ]["class"]
                    )
                )
                self.relay_board_port_name.setText(
                    "{0}".format(
                        site_settings.icicle_instrument_setup["instrument_dict"][
                            "relay_board"
                        ]["resource"]
                    )
                )
                self.relay_group.setDisabled(False)
            else:
                self.relay_device_name.setText("Manual Relay Control")
                self.relay_board_port_name.setText("")
            if self.ui_testing:
                self.relay_device_name.setText("UI Only")
                self.relay_board_port_name.setText("")

            self.relay_model_status = QLabel()

            relay_layout.addWidget(self.relay_board_port_label, 1, 0, 1, 1)
            relay_layout.addWidget(self.relay_board_port_name, 1, 1, 1, 1)
            relay_layout.addWidget(self.relay_device_label, 0, 0, 1, 1)
            relay_layout.addWidget(self.relay_device_name, 0, 1, 1, 1)
            self.relay_group.setLayout(relay_layout)

            self.mainLayout.addWidget(self.relay_group, 3, 0, 1, 1)

        if (
            "multimeter"
            in site_settings.icicle_instrument_setup["instrument_dict"].keys()
        ):
            self.multimeter = True

            self.multimeter_group = QGroupBox("Multimeter")
            self.multimeter_group.setDisabled(True)
            multimeter_layout = QGridLayout()
            self.multimeter_port_label = QLabel()
            self.multimeter_port_label.setText("Multimeter Port")
            self.multimeter_port_name = QLabel()

            self.multimeter_device_label = QLabel()
            self.multimeter_device_label.setText("Multimeter Device:")
            self.multimeter_device_name = QLabel()

            if not site_settings.manual_powersupply_control:
                self.multimeter_device_name.setText(
                    "{0}".format(
                        site_settings.icicle_instrument_setup["instrument_dict"][
                            "multimeter"
                        ]["class"]
                    )
                )
                self.multimeter_port_name.setText(
                    "{0}".format(
                        site_settings.icicle_instrument_setup["instrument_dict"][
                            "multimeter"
                        ]["resource"]
                    )
                )
                self.multimeter_group.setDisabled(False)
            else:
                self.multimeter_device_name.setText("Manual multimeter control")
                self.multimeter_port_name.setText("")
            if self.ui_testing:
                self.multimeter_device_name.setText("UI Only")
                self.multimeter_port_name.setText("")

            self.multimeter_status = QLabel()

            multimeter_layout.addWidget(self.multimeter_port_label, 1, 0, 1, 1)
            multimeter_layout.addWidget(self.multimeter_port_name, 1, 1, 1, 1)
            multimeter_layout.addWidget(self.multimeter_device_label, 0, 0, 1, 1)
            multimeter_layout.addWidget(self.multimeter_device_name, 0, 1, 1, 1)
            self.multimeter_group.setLayout(multimeter_layout)

            self.mainLayout.addWidget(self.multimeter_group, 3, 1, 1, 3)

        self.ArduinoGroup = ArduinoWidget()
        self.ArduinoGroup.stop.connect(self.GlobalStop)
        self.ArduinoControl = QCheckBox("Use arduino monitoring")
        self.ArduinoControl.setChecked(False)
        if self.ArduinoControl.isChecked():
            try:
                self.ArduinoControl.toggled.connect(self.switchArduinoPanel)
            except AttributeError:
                logger.error("Failed to connect arduino control")
                logger.error(traceback.format_exc())

        self.MainOption = QGroupBox("Main")

        kMinimumWidth = 120
        kMaximumWidth = 150
        kMinimumHeight = 30
        kMaximumHeight = 100

        self.SummaryButton = QPushButton("&Status summary")
        if not self.expertMode:
            self.SummaryButton.setDisabled(True)
        self.SummaryButton.setMinimumWidth(kMinimumWidth)
        self.SummaryButton.setMaximumWidth(kMaximumWidth)
        self.SummaryButton.setMinimumHeight(kMinimumHeight)
        self.SummaryButton.setMaximumHeight(kMaximumHeight)
        self.SummaryButton.clicked.connect(self.openSummaryWindow)
        if self.expertMode:
            self.SummaryButton.setDisabled(False)

        self.NewTestButton = QPushButton("&New")
        self.NewTestButton.setDefault(True)
        self.NewTestButton.setMinimumWidth(kMinimumWidth)
        self.NewTestButton.setMaximumWidth(kMaximumWidth)
        self.NewTestButton.setMinimumHeight(kMinimumHeight)
        self.NewTestButton.setMaximumHeight(kMaximumHeight)
        self.NewTestButton.clicked.connect(self.openNewTest)
        # Manual control warning is shown after the start window is created.
        self.NewTestButton.setDisabled(True)
        if self.ActiveFC7s != {} or self.ui_testing:
            self.NewTestButton.setDisabled(False)
        if self.ProcessingTest:
            self.NewTestButton.setDisabled(True)
        NewTestLabel = QLabel("Open new test")

        self.InstallButton = QPushButton("&Installation GUI")
        self.InstallButton.setMinimumWidth(kMinimumWidth)
        self.InstallButton.setMaximumWidth(kMaximumWidth)
        self.InstallButton.setMinimumHeight(kMinimumHeight)
        self.InstallButton.setMaximumHeight(kMaximumHeight)
        self.InstallButton.clicked.connect(self.openInstallationGUI)
        if self.ProcessingTest:
            self.InstallButton.setDisabled(True)
        InstallLabel = QLabel("Open installation (Dee view) map")

        self.ThermalTestButton = QPushButton("&Thermal Test")
        self.ThermalTestButton.setEnabled(True)

        self.ThermalModulesWindowButton = QPushButton("&Modules")

        self.ThermalModulesWindowButton.setMinimumWidth(kMinimumWidth)
        self.ThermalModulesWindowButton.setMaximumWidth(kMaximumWidth)
        self.ThermalModulesWindowButton.setMinimumHeight(kMinimumHeight)
        self.ThermalModulesWindowButton.setMaximumHeight(kMaximumHeight)
        self.ThermalModulesWindowButton.clicked.connect(self.openModulesWindow)

        self.ThermalTestButton.setMinimumWidth(kMinimumWidth)
        self.ThermalTestButton.setMaximumWidth(kMaximumWidth)
        self.ThermalTestButton.setMinimumHeight(kMinimumHeight)
        self.ThermalTestButton.setMaximumHeight(kMaximumHeight)
        self.ThermalTestButton.clicked.connect(self.thermalTestWindow)

        self.CoolerBox = QGroupBox(f"{site_settings.cooler} Controller", self)
        self.CoolerLayout = QGridLayout()
        if site_settings.cooler == "Peltier":
            self.CoolerLayout.addWidget(Peltier(100))
        elif site_settings.cooler == "Tessie":
            self.tessie_widget = Tessie(master=self)
            self.CoolerLayout.addWidget(self.tessie_widget)
        elif site_settings.cooler == "Manual":
            # Title label (Manual Cooling)
            title_label = QLabel("MANUAL COOLING")
            title_label.setFont(QFont("Arial", 16, QFont.Bold))
            title_label.setStyleSheet("color: gold;")  # Gold text
            title_label.setAlignment(Qt.AlignCenter)

            subtitle_label = QLabel("⚠ Proceed with Caution ⚠")
            subtitle_label.setFont(QFont("Arial", 12, QFont.Bold))
            subtitle_label.setStyleSheet("color: red;")  # Red warning text
            subtitle_label.setAlignment(Qt.AlignCenter)

            self.CoolerLayout.setRowStretch(0, 1)  # Add stretch at the top
            self.CoolerLayout.addWidget(
                title_label, 1, 0, Qt.AlignCenter
            )  # Centered title
            self.CoolerLayout.addWidget(
                subtitle_label, 2, 0, Qt.AlignCenter
            )  # Centered warning
            self.CoolerLayout.setRowStretch(3, 1)  # Add stretch at the bottom
        else:
            logger.error(
                'site_settings.cooler is invalid string. Must be "Peltier", "Tessie", or "Manual"'
            )

        self.CoolerBox.setLayout(self.CoolerLayout)
        self.mainLayout.addWidget(self.CoolerBox, 4, 0, 3, 1)
        layout = QGridLayout()
        layout.addWidget(self.NewTestButton, 0, 0, 1, 1)
        layout.addWidget(NewTestLabel, 0, 1, 1, 2)
        layout.addWidget(self.InstallButton, 1, 0, 1, 1)
        layout.addWidget(InstallLabel, 1, 1, 1, 2)

        self.ChillerOption = QGroupBox("Chiller", self)
        self.ChillerLayout = QGridLayout()
        self.ChillerOption.setLayout(self.ChillerLayout)

        # thermal chamber window open button widget
        layout.addWidget(self.ThermalTestButton, 4, 0, 1, 1)
        layout.addWidget(self.ThermalModulesWindowButton, 5, 0, 1, 1)

        self.MainOption.setLayout(layout)

        self.AppOption = QGroupBox()
        self.AppLayout = QHBoxLayout()

        if self.expertMode is False:
            self.ExpertButton = QPushButton("&Enter Expert Mode")
            self.ExpertButton.clicked.connect(self.goExpert)

        self.LogoutButton = QPushButton("&Logout")
        # Fixme: more conditions to be added
        if self.ProcessingTest:
            self.LogoutButton.setDisabled(True)
        self.LogoutButton.clicked.connect(self.destroyMain)
        self.LogoutButton.clicked.connect(self.setLoginUI)
        self.LogoutButton.clicked.connect(self.createLogin)

        self.ExitButton = QPushButton("&Exit")
        # Fixme: more conditions to be added
        if self.ProcessingTest:
            self.ExitButton.setDisabled(True)
        self.ExitButton.clicked.connect(self.close)
        if self.expertMode is False:
            self.AppLayout.addWidget(self.ExpertButton)
        self.AppLayout.addStretch(1)
        self.AppLayout.addWidget(self.LogoutButton)
        self.AppLayout.addWidget(self.ExitButton)
        self.AppOption.setLayout(self.AppLayout)

        self.mainLayout.addWidget(self.FirmwareStatus, 0, 0, 1, 1)
        self.mainLayout.addWidget(self.UseDefaultGroup, 1, 0, 1, 1)
        self.mainLayout.addWidget(self.HVPowerGroup, 2, 0, 1, 1)
        self.mainLayout.addWidget(self.LVPowerGroup, 2, 1, 1, 3)

        self.mainLayout.addWidget(self.MainOption, 0, 1, 2, 3)

        self.mainLayout.addWidget(self.LogoGroupBox, 7, 0, 1, 4)

        # Placing in try/except to avoid needing to change siteConfig
        try:
            self.MyLauda = LaudaWidget(100)
            self.ChillerLayout.addWidget(self.MyLauda)

            self.mainLayout.addWidget(self.ChillerOption, 4, 1, 3, 2)
            self.mainLayout.addWidget(self.ArduinoControl, 4, 3, 1, 1)
            self.mainLayout.addWidget(self.ArduinoGroup, 5, 3, 1, 2)
            self.mainLayout.addWidget(self.AppOption, 6, 3, 1, 1)
        except AttributeError:
            self.mainLayout.addWidget(self.ArduinoControl, 4, 1, 1, 3)
            self.mainLayout.addWidget(self.ArduinoGroup, 5, 1, 1, 3)
            self.mainLayout.addWidget(self.AppOption, 6, 1, 1, 3)

        self.setDefault()

        if site_settings.cooler == "Tessie":
            # In order to fit the coldbox website nicely, the GUI needs to be
            # at least this big
            self.resize(1420, 861)
            self.setMinimumSize(1420, 861)
            # Update Tessie widget with instruments if available
            if hasattr(self, 'tessie_widget') and self.instruments:
                self.tessie_widget.set_instruments(self.instruments)

        # create a dictionary to easily disable groupboxes later
        self.groupbox_mapping = {"hv": self.HVPowerGroup, "lv": self.LVPowerGroup}
        if self.relay:
            self.groupbox_mapping["relay"] = self.relay_group
        if self.multimeter:
            self.groupbox_mpaping["multimeter"] = self.multimeter_group

        # only for the simplified GUI so this default should not matter right?

    def setDefault(self):
        if self.expertMode is False:
            self.HVPowerGroup.setDisabled(True)
            self.LVPowerGroup.setDisabled(True)
            self.ArduinoGroup.disable()
            self.ArduinoControl.setDisabled(True)

    def update_instrument_info(self, key, info):
        self.connected_device_information[key] = info

    def connect_devices_starter(self):
        self.Wheel.setVisible(True)
        self.connect_devices_thread = LoadingThread(self.connect_devices, 50)
        self.connect_devices_thread.finished.connect(self.Wheel.close)
        self.connect_devices_thread.timer.timeout.connect(self.Wheel.update_spinner)
        self.connect_devices_thread.timer.start()
        self.connect_devices_thread.start()  # Start the thread

    def connect_devices(self):
        """
        Use defaults set in siteConfig.py to setup instrument cluster.
        If default_checkbox is not checked change this variable to reflect
        changes made in GUI
        """
        self.device_settings = site_settings.icicle_instrument_setup
        if not site_settings.manual_powersupply_control:
            if self.expertMode:
                if not self.default_checkbox.isChecked():
                    for key, value in self.connected_device_information.items():
                            self.device_settings[key] = value

            try:
                try:
                    self.instruments = self.connect_instruments_with_retry()
                except ValueError:
                    pass
                    # InstrumentCluster.__init__() throws a ValueError when called a second time.
                    # I don't think this error actually matters so just catching it for now.
                self.instruments.open()
                lv_on = False
                hv_on = False

                for number in self.instruments.get_modules().keys():
                    if self.instruments.status()[number]["hv"]:
                        hv_on = True
                        break
                for number in self.instruments.get_modules().keys():
                    if self.instruments.status()[number]["lv"]:
                        lv_on = True
                        break
                instrument_dict = self.instruments.get_instruments()
                coldbox = instrument_dict.get("cb")  # or whatever key was used in setup
                if coldbox:
                    temperature = coldbox.read_channel("TEMPERATURE_MEASURED", channel=0) 
                    for number in self.instruments.get_modules().keys():
                        print("temperature", temperature)  # self.instruments.get_temperature()[number]["cb"]
                if lv_on or hv_on:
                    self.instruments.off()
                if self.expertMode:
                    self.disable_instrument_widgets()

                else:
                    print("Thermal chamber is disabled in config. Skipping connection.")

            except Exception:
                logger.error(traceback.format_exc())
                self.errorMessageBoxSignal.emit("Please Check Instrument Connections")
                self.instruments = None
            
            # Update Tessie widget with instruments if available
            if (site_settings.cooler == "Tessie" and hasattr(self, 'tessie_widget') 
                and self.instruments is not None):
                self.tessie_widget.set_instruments(self.instruments)

        if self.expertMode:
            if self.ArduinoControl.isChecked():
                self.ArduinoGroup.setEnabled(True)
                self.ArduinoGroup.setBaudRate(site_settings.defaultSensorBaudRate)
                self.ArduinoGroup.setArduinoPanel()

    def openModulesWindow(self):
        """Open the modules window"""
        self.thermal_modules_window = ThermalModulesWindow(self)
        self.thermal_modules_window.show()

    def disable_instrument_widgets(self):
        """
        Use to disable the groupbox of LV, HV, relay board, and multimeter
        This is to prevent people from thinking they are changing device settings
        when they are really not.
        """
        self.HVPowerGroup.setDisabled(True)
        self.LVPowerGroup.setDisabled(True)
        if self.relay:
            self.relay_group.setDisabled(True)
        if self.multimeter:
            self.multimeter_group.setDisabled(True)

    def connect_instruments_with_retry(self, attempts=5, delay=5):
        last_exception = None

        for attempt in range(1, attempts + 1):
            try:
                instruments = InstrumentCluster(**self.device_settings)
                instruments.open()
                return instruments
            except ValueError:
                # Preserve current behavior for the existing Multiton/second-call issue.
                if getattr(self, "instruments", None):
                    self.instruments.open()
                    return self.instruments
                raise
            except Exception as e:
                last_exception = e
                logger.warning(
                    "Instrument connection attempt %s/%s failed: %s",
                    attempt,
                    attempts,
                    e,
                )

                if attempt < attempts:
                    time.sleep(delay)

        raise last_exception

    def reconnectDevices(self):
        if self.instruments and not site_settings.manual_powersupply_control:
            self.device_settings = site_settings.icicle_instrument_setup

            self.instruments.close()
            # I believe that this should "free" the memory taken by the previous instance
            # of InstrumentCluster(), however, it is at the will of the garbage collector
            self.instruments = None

            self.relay_remote_control.setDisabled(False)
            self.multimeter_remote_control.setDisabled(False)

            for instrument, useFlag in self.desired_devices.items():
                if useFlag and instrument in self.groupbox_mapping:
                    self.groupbox_mapping[instrument].setDisabled(False)

        else:
            logger.info("You are running in manual mode. Reconnecting does nothing")

    def reCreateMain(self):
        print("Refreshing the main page")
        self.createMain()
        self.checkFirmware()

    def disableBoxs(self):
        self.FirmwareStatus.setDisabled(True)
        self.MainOption.setDisabled(True)

    def enableBoxs(self):
        self.FirmwareStatus.setDisabled(False)
        self.MainOption.setDisabled(False)

    def destroyMain(self):
        self.expertMode = False
        
        # Stop Tessie monitoring if active
        if (site_settings.cooler == "Tessie" and hasattr(self, 'tessie_widget')):
            self.tessie_widget.stop_temperature_monitoring()
        
        self.FirmwareStatus.deleteLater()
        self.UseDefaultGroup.deleteLater()
        self.HVPowerGroup.deleteLater()
        self.LVPowerGroup.deleteLater()
        if self.relay:
            self.relay_group.deleteLater()
        if self.multimeter:
            self.multimeter_group.deleteLater()
        self.ArduinoGroup.deleteLater()
        self.ArduinoControl.deleteLater()
        self.CoolerBox.deleteLater()
        self.MainOption.deleteLater()
        self.ChillerOption.deleteLater()
        self.AppOption.deleteLater()
        self.LogoGroupBox.deleteLater()
        self.mainLayout.removeWidget(self.FirmwareStatus)
        self.mainLayout.removeWidget(self.HVPowerGroup)
        self.mainLayout.removeWidget(self.UseDefaultGroup)
        self.mainLayout.removeWidget(self.LVPowerGroup)
        if self.relay:
            self.mainLayout.removeWidget(self.relay_group)
        if self.multimeter:
            self.mainLayout.removeWidget(self.multimeter_group)
        self.mainLayout.removeWidget(self.ArduinoGroup)
        self.mainLayout.removeWidget(self.ArduinoControl)
        self.mainLayout.removeWidget(self.CoolerBox)

        self.mainLayout.removeWidget(self.MainOption)
        self.mainLayout.removeWidget(self.ChillerOption)
        self.mainLayout.removeWidget(self.AppOption)
        self.mainLayout.removeWidget(self.LogoGroupBox)
        QApplication.closeAllWindows()

    def thermalTestWindow(self):
        
        try: 
            logger.debug("Attempting to connect to thermal chamber")
            self.chamber = F4TTemperatureChamber()
        except Exception as e:
            logger.error("Failed to connect to thermal chamber: %s" % e)
            self.chamber = None
        
        if not self.chamber or not getattr(self.chamber, "enabled", False):
            QMessageBox.warning(
                self,
                "Thermal Chamber Status",
                "Thermal chamber is not configured.\n\nPlease check the thermal chamber IP address and port in the JSON file.",
            )
            return

        QMessageBox.information(
            self,
            "Thermal Chamber Status",
            "Thermal chamber is configured and ready.",
        )

        """Open the thermal test window"""
        self.thermal_window = ThermalTestWindow(self, self.chamber)
        self.thermal_window.show()
        
    def openInstallationGUI(self):
        if getattr(self, "InstallWindow", None) is None:
            self.InstallWindow = QtInstallationWindow(self)
        self.InstallWindow.show()
        self.InstallWindow.raise_()
        self.InstallWindow.activateWindow()

    def openNewTest(self, install_module=None):
        # install_module is the Installation GUI's module dict when the test was
        # launched from the Dee map; None for a normal "New" test.
        self.install_context = install_module
        if self.ui_testing and not self.ActiveFC7s:
            FwModule = [
                QtBeBoard(BeBoardID="0", boardName="fc7.dummy", ipAddress="0.0.0.0")
            ]
        else:
            FwModule = [
                board_object
                for firmware, board_object in self.FwDict.items()
                if firmware in self.ActiveFC7s.values()
            ]
        print(f"FwModule is: {[board.getBoardName() for board in FwModule]}")
        self.StartNewTest = QtStartWindow(self, FwModule)
        self.StartNewTest.raise_()
        self.StartNewTest.activateWindow()
        if install_module:
            try:
                self.StartNewTest.applyPrefill(
                    self.InstallWindow.model.module_info(module_id(install_module))
                )
            except Exception:
                logger.error(traceback.format_exc())
        self.manual_control_warning(parent=self.StartNewTest)

        self.NewTestButton.setDisabled(True)
        self.InstallButton.setDisabled(True)
        self.LogoutButton.setDisabled(True)
        self.ExitButton.setDisabled(True)
        pass

    def openSummaryWindow(self):
        self.SummaryViewer = QtSummaryWindow(self)
        self.SummaryButton.setDisabled(True)
    def releaseHVPowerPanel(self):
        if self.instruments:
            self.instruments.hv_off()
            try:
                self.HVPowerCombo.setDisabled(False)
                self.HVPowerStatusValue.setText("")
                self.UseHVPowerSupply.setDisabled(False)

            except Exception:
                logger.error("HV PowerPanel not released properly")
                logger.error(traceback.format_exc())
        else:
            logger.info("You must manually turn off the HV")

    def enableDevice(self, device):
        """Keep track of whether a device wants to be used"""
        self.desired_devices[device] = 1 if (self.desired_devices[device] == 0) else 0

    def releaseLVPowerPanel(self):
        if self.instruments:
            self.instruments.lv_off(1)
            self.LVPowerCombo.setDisabled(False)
            self.LVPowerStatusValue.setText("")
        else:
            logger.info("You must manually turn on LV power supply")

    def switchArduinoPanel(self):
        if self.ArduinoControl.isChecked():
            self.ArduinoGroup.enable()
        else:
            self.ArduinoGroup.releaseArduinoPanel()
            self.ArduinoGroup.disable()

    def checkFirmware(self):
        for index, firmwareName in enumerate(site_settings.FC7List.keys()):
            fileName = self.LogList[index]
            if firmwareName not in self.ActiveFC7s:
                FwStatusComment, FwStatusColor, FwStatusVerbose = fwStatusParser(
                    self.FwDict[firmwareName], fileName
                )
                self.StatusList[index + 1][1].setText(FwStatusComment)
                self.StatusList[index + 1][1].setStyleSheet(FwStatusColor)
                self.FwStatusVerboseDict[str(firmwareName)] = FwStatusVerbose
            # This if was added for a test.
            if self.expertMode:
                self.UseButtons[index].setDisabled(False)
        if self.ActiveFC7s != {}:
            for index in self.ActiveFC7s.keys():
                self.StatusList[index + 1][1].setText("Connected")
                self.StatusList[index + 1][1].setStyleSheet("color: green")
                self.occupyFw("{0}".format(index))

    def refreshFirmware(self):
        for i in range(len(site_settings.FC7List.items())):
            self.UseButtons[i].setDisabled(False)
        if self.ActiveFC7s != {}:
            for index in self.ActiveFC7s.keys():
                self.occupyFw("{0}".format(index))

    def getFwComment(self, BeBoard: QtBeBoard, fileName):
        comment, color, verboseInfo = fwStatusParser(BeBoard, fileName)
        return comment, color, verboseInfo

    def getIndex(self, element, List2D):
        for index, item in enumerate(List2D):
            if item[0].text() == element:
                return index - 1
        return -1

    def switchFw(self, index):
        if self.UseButtons[int(index)].isChecked():
            self.occupyFw(index)
        else:
            self.releaseFw(index)
            self.checkFirmware

    def occupyFw(self, index):
        if self.StatusList[int(index) + 1][1].text() == "Connected":
            self.NewTestButton.setDisabled(False)
        for i, button in enumerate(self.UseButtons):
            if i == int(index):
                button.setChecked(True)
                button.setText("&In use")
                button.setDisabled(False)
                self.CheckButton.setDisabled(True)
                self.ActiveFC7s[i] = self.StatusList[i + 1][0].text()
            else:
                # button.setDisabled(True)
                pass

    def releaseFw(self, index):
        for i, button in enumerate(self.UseButtons):
            if i == int(index):
                del self.ActiveFC7s[i]
                button.setText("&Use")
                button.setDown(False)
                button.setDisabled(False)
                self.CheckButton.setDisabled(False)
                if self.ActiveFC7s == {}:
                    self.NewTestButton.setDisabled(True)
            else:
                button.setDisabled(False)

    def showCommentFw(self, index):
        fwName = self.StatusList[int(index) + 1][0].text()
        comment = self.StatusList[int(index) + 1][1].text()
        solution = FwStatusCheck[comment]
        verboseInfo = self.FwStatusVerboseDict[
            self.StatusList[int(index) + 1][0].text()
        ]
        self.FwStatusWindow = QtFwStatusWindow(self, fwName, verboseInfo, solution)

    def showLogFw(self, index):
        fileName = self.LogList[int(index)]
        self.FwLogWindow = QtFwCheckWindow(self, fileName)

    def setuDTCFw(self, index):
        fwName = self.StatusList[int(index) + 1][0].text()
        firmware = self.FwDict[fwName]
        changeuDTCDialog = QtuDTCDialog(self, firmware)

        response = changeuDTCDialog.exec_()
        if response == QDialog.Accepted:
            firmware.setFPGAConfig(changeuDTCDialog.uDTCFile)

        self.checkFirmware()

    def goExpert(self):
        self.expertMode = True

        ## Authority check for expert mode

        self.destroyMain()
        self.createMain()
        self.checkFirmware()

    ###############################################################
    ##  Global stop signal
    ###############################################################
    @QtCore.pyqtSlot()
    def GlobalStop(self):
        print("Critical status detected: Emitting Global Stop signal")
        self.globalStop.emit()
        if not self.instruments:
            logger.info("Manual power control: you must turn off the power supplies yourself")
            return
        try:
            self.instruments.off()
            if self.expertMode:
                self.releaseHVPowerPanel()
                self.releaseLVPowerPanel()
        except Exception:
            QMessageBox.critical(
                None,
                "Cold Box Connection Error",
                "Warning: connection lost with the cold box.\n\n"
                "The instruments could not be switched off. Please check the "
                "connection to the cold box.",
            )

    ###############################################################
    ##  Main page and related functions  (END)
    ###############################################################
    def manual_control_warning(self, parent=None):
        if site_settings.manual_powersupply_control:
            message_box = QMessageBox(parent or self)
            message_box.setIcon(QMessageBox.Warning)
            message_box.setWindowTitle("Manual Control")
            message_box.setText(
                "You have opted for manual power supply control. "
                "The GUI will not turn LV, HV or cooling on or off; "
                "set them yourself before starting a test.\n\n"
                "Only single tests that don't ramp LV or HV are available. "
                "If this is incorrect, log out and uncheck manual power control "
                "on the login screen."
            )
            message_box.setStandardButtons(QMessageBox.Ok)
            message_box.setWindowModality(Qt.WindowModal)
            message_box.exec()

    def closeEvent(self, event):
        reply = QMessageBox.question(
            self,
            "Window Close",
            "Are you sure you want to exit ?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )

        if reply == QMessageBox.Yes:
            # If running with the Tessie coldbox controller, ensure its
            # background monitoring thread is stopped to avoid worker leaks.
            if site_settings.cooler == "Tessie":
                try:
                    if hasattr(self, 'tessie_widget') and self.tessie_widget is not None:
                        if hasattr(self.tessie_widget, 'stop_temperature_monitoring'):
                            self.tessie_widget.stop_temperature_monitoring()
                except Exception:
                    logger.debug("Failed to stop Tessie monitoring cleanly during application shutdown")
            print("Application terminated")
            if self.instruments is not None:
                try:
                    self.instruments.off()
                except Exception:
                    QMessageBox.critical(
                        None,
                        "Cold Box Connection Error",
                        "Warning: connection lost with the cold box.\n\n"
                        "The instruments could not be switched off during shutdown. "
                        "Please check the connection to the cold box.",
                    )

            # If you didn't start the Peltier controller, tempPower won't be defined
            if site_settings.cooler == "Peltier":
                try:
                    if self.expertMode:
                        self.PeltierCooling.shutdown()
                    else:
                        self.SimpleMain.worker.abort_worker()
                        self.SimpleMain.Peltier.sendCommand(
                            self.SimpleMain.Peltier.createCommand(
                                "Power On/Off Write",
                                ["0", "0", "0", "0", "0", "0", "0", "0"],
                            )
                        )
    
                except Exception as e:
                    logger.error(f"Could not shutdown Peltier: {e}")
                    logger.error(traceback.format_exc())
                    pass

            try:
                os.system("rm -r {}/Gui/.tmp/*".format(os.environ.get("GUI_dir")))
            except Exception as e:
                logger.error(f"Error {0}".format(e))
                logger.error(traceback.format_exc())

            event.accept()
        else:
            event.ignore()

"""if __name__ =="__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())"""
