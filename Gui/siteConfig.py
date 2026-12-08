import json
import logging
from MonitoringSettings import Monitor_SleepTime
from pathlib import Path

CONFIG_VER = 10

# Customize the logging configuration
logging.basicConfig(
   level=logging.INFO,
   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
   filename='my_project.log',  # Specify a log file
   filemode='w'  # 'w' for write, 'a' for append
)

logger = logging.getLogger(__name__) 

######################################################################
# To be edited by expert as default setting for Hardware configuration
######################################################################

# Set gpib debug mode to True if you want to see SCPI commands sent to HV and LV devices:
GPIB_DebugMode = False


##  The following block sets defaults that are to be used in the simplified (non-expert) mode.  ##

# default mode for LV powering (Direct,SLDO,etc)
defaultPowerMode = "SLDO"

##################################



#default BaudRate for Arduino sensor
defaultSensorBaudRate = 9600
defaultArduino = "Arduino SA Uno R3 (CDC ACM) ACM0"

#Coldbox variables
cooler = "Manual" # "Peltier" or "Manual" or "Tessie".
usePeltier = False #The "cooler" variable will be used in the future, but this line is needed for the current version of the GUI

tessie_url = "http://coldbox:3000/"
alternative_tessie_url = "http://coldbox:3000/guiOSU.html"

defaultPeltierPort = '/dev/ttyUSBPeltier'
defaultPeltierBaud = 9600
defaultPeltierSetTemp = 10
defaultPeltierWarningTemp = 40

coldboxRoomTemp = 10
#################################

# Temperature Chamber Variables
# Only UIC and OSU should be setting this variable. This is to control
# the f4t thermal chamber (this is NOT the same as the UIC coldbox used for standard
# module testing!)
#temp_chamber_resource = "TCPIP::128.146.33.179::5025::SOCKET"

# Icicle variables

# Set this variable to use your powersupplies manually
# IF THIS VARIABLE IS SET, THEN ICICLE_INSTRUMENT_SETUP WILL NOT BE USED
manual_powersupply_control = False

# Enable UI-only testing mode (no FC7 or hardware connections).
UI_testing = False
if UI_testing:
	manual_powersupply_control = True

# Load instrument setup from json file
# If the json filename contains 'auto', channels will be automatically assigned as listed in Working Channels
try:
    json_setup = 'jsonFiles/instruments_osu_adcboardsldo.json'
    with open(json_setup, 'r') as file:
    	icicle_instrument_setup = json.load(file)
except FileNotFoundError:
    print("Error: 'data.json' not found.")
    exit()

#Set peak voltage for bias scan.  Make sure this value is negative or it could damage the sensor.
IVcurve_range = {
    "IVCurve" 		: 	-120, #Maximum voltage in Volts to be used in IVcurve prior to Parylene coating
	"IVCurve_High"	:	-350 #Maximum voltage in Volts to be used in IVcurve after Parylene coating
}

## Specify whether of not you want to monitor chip temperature during the tests ##
## Set this to "1" if you want the monitoring enabled.  Set it to "0" if you want it disabled. ##
Monitor_RD53A = "1"
Monitor_CROC = "1"

SLDOScan_probecard = {
    "1x2":{
		"voltage":2.98,
		"starting current":1.0,
		"target current":5.6,  #set this back to 5.6 after testing
		"step size":.2
	},
	"quad":{
		"voltage":2.98,
		"starting current":1.0,
		"target current":8.0,
		"step size":.2
	},
    "physics seconds": 1.5*int(Monitor_SleepTime['SLDOScan_GADC'])/1000,
}

SLDOScan_GADC = {
    "1x2":{
		"voltage":2.98,
		"starting current":3.6,
		"target current":5.6,  #set this back to 5.6 after testing
		"step size":.2
	},
	"quad":{
		"voltage":2.98,
		"starting current":7.2,
		"target current":8.0,
		"step size":.2
	},
    "physics seconds": 1.5*int(Monitor_SleepTime['SLDOScan_GADC'])/1000,
    "multipliers":{"VDD":2, "VIN":4}
}

# Settings for SLDOScan_GADC when it runs in ramp-down-only mode (FullPerformance
# sequences, see SLDO_GADC_RAMP_DOWN_SEQUENCES in TestHandler.py): ramps up to the
# target current without measuring, then measures on the way down to the starting current.
# Kept separate from SLDOScan_GADC, which the probe-card SLDOScan also uses.
SLDOScan_GADC_RampDown = {
    "1x2":{
		"voltage":2.98,
		"starting current":2.5,
		"target current":6.0,
		"step size":.2
	},
	"quad":{
		"voltage":2.98,
		"starting current":6.0,
		"target current":10.0,
		"step size":.2
	},
    "physics seconds": 1.5*int(Monitor_SleepTime['SLDOScan_GADC'])/1000,
    # Wait after each current change before measuring (all LV channels step together)
    "settle seconds": 1.0,
}

Trimbit_GADC = {
    "physics seconds": 1.5*int(Monitor_SleepTime['TrimbitScan_GADC'])/1000,
	"multipliers":{"VDD":2}
}

forward_bias_voltage = 0.5 #positive voltage used to run a forward-reverse bias bump bond test


## Update this dictionary for the IP addreses of your FC7 devices ##
    
FC7List = icicle_instrument_setup['fc7_address_dict']
icicle_instrument_setup.pop('fc7_address_dict')
if UI_testing:
	FC7List = {}

## Update this list with all working TEC channels in your coldbox
## Channel assignments will follow this list sequentially per number of modules entered in the GUI
## Note this is only used when setting up with an 'auto' json file
WorkingChannels = [
	1,
	2,
	3,
	4,
    5,
	6,
	7,
	8
]

## Update this dictionary for your simple mode cable mappings ##
CableMapping = {
    "0" : {"FC7": "fc7.board.1", "FMCID": "L12", "FMCPort": "0"},
    "1" : {"FC7": "fc7.board.1", "FMCID": "L12", "FMCPort": "0"},
}

## Establish thresholds for chip temperature readings. A chip reading above the
## emergency threshold will abort the test.
Warning_Threshold = 25
Emergency_Threshold = 40

## Configuring the current settings for each module type.  These values are in Amps. 
ModuleCurrentMap = {
	"SCC" : 0.6,
	"TFPX RD53A Quad" : 6.5,
	"TEPX RD53A Quad" : 6,
	"TBPX RD53A Quad" : 6.5,
	"TFPX CROC 1x2"  : 3.6,
	"TFPX CROC Quad" : 7.2,
	"CROC SCC"  : 1.8,
	"TEPX CROC 1x2"  : 3.6,
	"TEPX CROC Quad" : 7.2,
	"TBPX CROC 1x2"  : 3.6,
	"TBPX CROC Quad" : 7.2,
}

## Configuring the voltage limit for each module type when operating in SLDO mode.  These values are in Volts.
ModuleVoltageMapSLDO = {
	"SCC" : 1.8,
	"TFPX RD53A Quad" : 2.98,
	"TEPX RD53A Quad" : 2.0,
	"TBPX RD53A Quad" : 2.98,
	"TFPX CROC 1x2"  : 2.98,
	"TEPX CROC 1x2"  : 2.3,
	"TBPX CROC 1x2"  : 2.3,
	"TFPX CROC Quad" : 2.98,
	"TEPX CROC Quad" : 2.98,
	"TBPX CROC Quad" : 2.98,
	"CROC SCC"  : 1.8,
}

###### Should not be using direct voltage, so this block can probably be removed #####
##  Configuring the voltage settings for each module type.  These values are in Volts.
ModuleVoltageMap = {
	"SCC" : 1.3,
	"CROC SCC"  : 1.6,
}
#####################################################


######  can probably remove this block  #############
#setting the sequence of threshold tuning targets:
#defaultTargetThr = ['2000','1500','1200','1000','800']

##### The following settings are for SLDO scans developed for Purdue.#####
##### Do not modify these settings unless you know what you are doing.####
#default settings for SLDO scan.
defaultSLDOscanVoltage = 0.0
defaultSLDOscanMaxCurrent = 0.0
#####################################################

BASE_DIR = Path("/home/cmsTkUser/Ph2_ACF_GUI/Gui")
temp_chamber_cache_file = str(BASE_DIR / "jsonFiles" / "instruments_osu_auto.json")


try:
    with open(temp_chamber_cache_file, "r") as f:
        data = json.load(f)
        connection = data.get("thermal_chamber_connection", {})
        chamber_ip = str(connection.get("ip") or "").strip()
        chamber_port = str(connection.get("port") or "").strip()
except Exception as e:
    logger.info("Load failed: %s" % e)
#####################################################
