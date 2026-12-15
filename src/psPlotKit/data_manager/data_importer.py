import h5py
import numpy as np
import glob
import copy
import re
from psPlotKit.util import logger
from psPlotKit.data_manager.ps_data import PsData, CustomUnits
import difflib
import time
import json

__author__ = "Alexander V. Dudchenko "

_logger = logger.define_logger(__name__, "PsDataImport", level="INFO")


class PsDataImport:
    def __init__(
        self,
        data_location,
        group_keys=None,
        data_keys=None,
        default_return_directory=None,
    ):
        if group_keys is None:
            group_keys = ["outputs"]
        if data_keys is None:
            data_keys = ["values", "value"]
        _logger.info("data import v0.3")
        _logger.info("Importing file {}".format(data_location))
        self.default_return_directory = default_return_directory
        if ".h5" in data_location:
            self.h5_fileLocation = data_location
            self.get_h5_file(self.h5_fileLocation)
            self.json_mode = False
        elif ".json" in data_location:
            self.json_fileLocation = data_location
            self.get_json_file(self.json_fileLocation)
            self.h5_mode = False
        else:
            raise ImportError(
                "File type provided is not supported. Please provide .json or .h5 file format"
            )
        self.group_keys = group_keys
        self.data_keys = data_keys
        self.search_keys = True
        self.cur_dir = None
        self.selected_directory = None

        self.file_index = {}
        self.directory_indexes = {}
        self.get_file_directories()
        self.get_directory_contents()
        self.directory_keys = []
        self.only_feasible = True
        """ specified cut off for searching for near keys """
        self.search_cut_off = 0.6
        """ number of near keys to return """
        self.num_keys = 1
        self.custom_units = CustomUnits()

    def _perform_data_tests(self, directory_contents):
        termination_test = any(
            [term_key in directory_contents.keys() for term_key in self.group_keys]
        )
        data_test = any(
            [term_key in directory_contents.keys() for term_key in self.data_keys]
        )
        return termination_test, data_test

    def get_file_directories(self):
        self.directories = []

        def get_directory(current_file_loc, cur_dir="", prior_dir=""):
            cur_dir_original = cur_dir
            if hasattr(current_file_loc, "keys"):
                termination_test, data_test = self._perform_data_tests(current_file_loc)
                if termination_test:
                    if cur_dir not in self.directories:
                        self.directories.append(cur_dir)
                        return False
                elif data_test:
                    if prior_dir not in self.directories:
                        self.directories.append(prior_dir)
                        return False
                for key in current_file_loc.keys():
                    if cur_dir == "":
                        cur_dir = key
                    else:
                        cur_dir = cur_dir_original + "/" + key
                    termination_found = get_directory(
                        current_file_loc[key],
                        cur_dir=cur_dir,
                        prior_dir=cur_dir_original,
                    )
                    if termination_found:
                        break

        get_directory(self.raw_data_file)
        # assert False
        for d in self.directories:
            self.file_index[d] = {}
        # assert False
        self.get_unique_directories()
        # assert False
        for directory in self.directories:
            _logger.info("Found directory: {}".format(directory))
        # assert False

    def get_unique_directories(self):
        """this will go through all file directories and pull out only unique ones
        adding reference to file_index, global_unique_directories, and directory_indexes
        """

        def str_to_num(str_val):
            try:
                str_val = int(str_val)
            except ValueError:
                try:
                    str_val = float(str_val)
                except ValueError:
                    pass
            return str_val

        _logger.info("Getting directories")
        self.global_unique_directories = []
        key_arr = []
        key_len = []
        for d in self.directories:
            keys = d.split("/")
            if "" in keys:
                keys.remove("")
            key_arr.append(keys)
            key_len.append(len(keys))
        unique_dir = []

        if len(self.directories) == 1:
            unique_dir = self.directories
            self.global_unique_directories = self.directories
            self.file_index[d]["unique_directory"] = self.directories[0]

        else:

            for idx, d in enumerate(self.directories):
                num_unique_keys = key_len[idx]
                unique_dir = []
                if num_unique_keys == 1:
                    _idx = np.where(np.array(key_len) == 1)[0]
                    for i in _idx:
                        unique_dir = unique_dir + list(key_arr[i])
                else:
                    _idx = np.where(np.array(key_len) == num_unique_keys)[0]
                    ka = []
                    for i in _idx:
                        ka.append(key_arr[i])
                    ka = np.array(ka, dtype=str)
                    for row in ka.T:
                        uq_dirs = np.unique(row).tolist()
                        if len(uq_dirs) > 1:
                            unique_dir = unique_dir + list(uq_dirs)
                array_being_processed = d.split("/")
                if "" in array_being_processed:
                    array_being_processed.remove("")
                current_dir = []
                for _id, key in enumerate(array_being_processed):
                    if str(key) in unique_dir:
                        kf = str_to_num(key)
                        prior_idx = _id - 1
                        ldir = []
                        if prior_idx >= 0 and array_being_processed[
                            prior_idx
                        ] not in str(current_dir):
                            ldir.append(tuple([array_being_processed[prior_idx], kf]))
                        else:
                            ldir.append(kf)

                        for ld in ldir:
                            current_dir.append(ld)
                            if ld not in self.directory_indexes:
                                self.directory_indexes[ld] = []
                            self.directory_indexes[ld].append(d)
                            if "unique_directory" not in self.file_index[d]:
                                self.file_index[d]["unique_directory"] = [ld]
                            else:
                                self.file_index[d]["unique_directory"].append(ld)
                            if ld not in self.global_unique_directories:
                                self.global_unique_directories.append(ld)
        _logger.info(
            "global unique directory keys: {}".format(self.global_unique_directories)
        )
        clean_up = []
        for d in self.directories:
            if "unique_directory" not in self.file_index[d]:
                clean_up.append(d)
                _logger.info(
                    "{} contains no directory, is it empty?, removing!".format(d)
                )
            else:
                _logger.info(
                    "{} contains unique directory {}".format(
                        d, self.file_index[d]["unique_directory"]
                    )
                )
        for cl in clean_up:
            self.directories.remove(cl)
            del self.file_index[cl]

    def get_directory_contents(self):
        self.sub_contents = []
        self.unique_data_keys = []
        t = time.time()
        for d in self.file_index:
            _logger.info(f"Getting directory contents for {d}")
            file_data = self._get_raw_data_contents(d)
            termination_test, _ = self._perform_data_tests(file_data)
            for k, sub_data in file_data.items():
                if hasattr(sub_data, "keys"):
                    _, data_test = self._perform_data_tests(sub_data)

                    if termination_test:

                        if k not in self.sub_contents:
                            self.sub_contents.append(k)
                        if k not in self.file_index[d]:
                            self.file_index[d][k] = {}
                            self.file_index[d][k]["data_keys"] = []
                        if len(sub_data.keys()) > 0:
                            self.file_index[d][k]["data_keys"] += list(sub_data.keys())
                            self.unique_data_keys += list(sub_data.keys())

                    elif data_test:
                        if "data_keys" not in self.file_index[d]:
                            self.file_index[d]["data_keys"] = []
                        self.file_index[d]["data_keys"].append(k)
                        self.unique_data_keys.append(k)
                else:
                    if "_data" not in self.file_index[d]:
                        self.file_index[d]["_data"] = [k]
                        self.sub_contents.append("_data")
                        _logger.info("created auto data directory _data")
                    if k not in self.file_index[d]["_data"]:
                        self.file_index[d]["_data"].append(k)
        self.unique_data_keys = np.unique(self.unique_data_keys).tolist()
        if len(self.sub_contents) == 0:
            _logger.info("Unique data keys found {}".format(self.unique_data_keys))
        else:
            _logger.info("Data types found: {}".format(self.sub_contents))
            _logger.info(
                "Unique data keys found: {}".format(len(self.unique_data_keys))
            )
        _logger.info("Getting data types took: {}".format(time.time() - t))

    def get_selected_directories(self, directory_keys):
        t = time.time()
        selected_directories = []
        if directory_keys is None:
            _logger.info("Searching in all directories")

            return self.directories
        else:
            for d in self.directories:
                if all(sdk in d for sdk in directory_keys):
                    selected_directories.append(d)
                    _logger.info("User selected {}".format(d))
            _logger.debug("get_selected_directories took: {}".format(time.time() - t))

            return selected_directories

    @staticmethod
    def _directory_matches(directory, unique_labels, search_directories):
        """Return True if *directory* matches any entry of *search_directories*.

        An entry matches when it equals one of the directory's unique labels
        (e.g. ``("erd_type", "pressure_exchanger")`` or ``"membrane_cost"``),
        equals an element of a tuple label (e.g. ``"pressure_exchanger"``),
        or is a string contained in the directory path.
        """
        labels = unique_labels if isinstance(unique_labels, list) else []
        for sd in search_directories:
            if sd in labels:
                return True
            if any(isinstance(lbl, tuple) and sd in lbl for lbl in labels):
                return True
            if isinstance(sd, str) and sd in directory:
                return True
        return False

    def test_if_in_directory(self, directory, directory_keys):
        if directory_keys is None:
            return True
        else:
            if any(sdk in directory for sdk in directory_keys):
                return True
            else:
                return False

    def get_data(
        self,
        data_key_list=None,
        directories=None,
        num_keys=None,
        exact_keys=False,
        match_accuracy=None,
        PsDataManager=None,
    ):
        """method for automatic retrivale of data from h5 file generated by
        ps tool or loop tool
            data_key_list : a list of keys to extract, can be list of keys
            or a list of dicts examples
                list example:
                PsDataManager: PsDataManager instance into which the data is to be loaded
                data_key_list=['fs.costing.LCOW','fs.water_recovery']
                exact_keys: if exact h5keys are provided or not
                list of dicts example:
                    dict should contain:
                        'filekey': key in h5 or json file
                        'return_key': key to use when returning data (this will replace filekey)
                        'units': (optional) - this will convert imported units if avaialble to supplied units
                        'assign_units': (optional) - this will overwrite default units to specified unit
                        'conversion_factor': (optional) - this will apply manual conversion factor to raw data before assigning units
                            only works when user passes in 'assign_units' option.
                        'directory': (optional) - extra directory label appended to the
                            storage directory, e.g. (dir_1, 'cdir', return_key)
                        'search_directories': (optional) - only import this key from
                            directories matching one of these labels or path substrings
                data_key_list=[{'filekey':'fs.costing.LCOW',
                                'return_key':'LCOW'
                                "assign_units": "USD/m**3"},
                                {'filekey':'fs.water_recovery',
                                'return_key':'Water recovery',
                                'units': '%'}]
                num_keys: (optional) - how many keys to return if more the 1 is found for similar named keys
                exact_keys: (optional) - if exact keys should be imported
                match_accuracy: (optional) - minimum similarity in percent (0-100) for
                    fuzzy key matching when exact_keys == False (default 60)
        """

        ts = time.time()
        if num_keys != None:
            self.num_keys = num_keys
        if match_accuracy != None:
            self.search_cut_off = match_accuracy / 100
        if data_key_list == None:
            data_key_list = self.unique_data_keys
            exact_keys = True
            _logger.info("User did not provide data key list, importing ALL data!")
        if directories is None:
            _logger.info("No directories specified, importing all directories!")
        if not isinstance(data_key_list, (list, tuple)):
            raise TypeError("Data key list must be type of list")
        if PsDataManager is None:
            data_dict = {}
        selected_directories = self.get_selected_directories(directories)
        _logger.info("got selected directories {} seconds!".format(time.time() - ts))
        _logger.info(
            "Searching for {} keys: {}. unique keys".format(
                len(data_key_list), len(self.unique_data_keys)
            )
        )
        for directory in selected_directories:
            unique_labels = self.file_index[directory]["unique_directory"]
            for dkl in data_key_list:
                if isinstance(dkl, dict):
                    key = dkl["filekey"]
                    return_key = dkl["return_key"]
                    key_search_dirs = dkl.get("search_directories", None)
                    save_directory = dkl.get("directory", None)
                    import_options = dkl
                else:
                    key = dkl
                    return_key = None
                    key_search_dirs = None
                    save_directory = None
                    import_options = {}
                if key_search_dirs is not None and not self._directory_matches(
                    directory, unique_labels, key_search_dirs
                ):
                    continue
                data_keys, data_type = self._get_nearest_key(directory, key, exact_keys)
                if data_keys is None:
                    continue
                for i, dk in enumerate(data_keys):
                    data = self._get_data_set_auto(
                        directory, data_type, dk, data_object_options=import_options
                    )
                    if data is None:
                        continue
                    key_return = dk if return_key is None else return_key
                    if len(data_keys) > 1:
                        index_str = data.key_index_str
                        if index_str is None:
                            index_str = i
                        _return_key = tuple([key_return, index_str])
                    else:
                        _return_key = key_return
                    return_dir = self._build_return_directory(
                        unique_labels, save_directory
                    )
                    data.set_label(_return_key)

                    if PsDataManager is not None:
                        PsDataManager.add_data(return_dir, _return_key, data)
                    else:
                        data_dict[return_dir, _return_key] = data

        _logger.info("Done importing data in {} seconds!".format(time.time() - ts))
        if PsDataManager is not None:
            return PsDataManager
        else:
            return data_dict

    def _build_return_directory(self, unique_labels, save_directory=None):
        """Build the storage directory for imported data.

        Returns a tuple of directory labels, or *None* for a single-directory
        file without a default return directory or custom directory.
        """
        if isinstance(unique_labels, list):
            return_dir = [lbl for lbl in unique_labels if lbl != "_auto_temp"]
        else:
            # single directory file: the data is stored without a directory
            return_dir = []
        if self.default_return_directory is not None:
            return_dir = [self.default_return_directory] + return_dir
        if save_directory is not None:
            return_dir.append(save_directory)
        if not return_dir:
            return None
        return tuple(return_dir)

    def close(self):
        """Close the underlying h5 file (no-op for JSON files)."""
        if getattr(self, "h5_mode", False) and hasattr(self.data_file, "close"):
            try:
                self.data_file.close()
            except Exception:  # file may already be closed
                pass

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def get_h5_file(self, location):
        self.data_file = h5py.File(location, "r")
        self.raw_data_file = self.data_file
        self.h5_mode = True

    def get_json_file(self, location):
        with open(location) as f:
            self.data_file = json.load(f)
            self.raw_data_file = self.data_file
        self.json_mode = True

    def _get_data_set_auto(
        self, directory, data_type, data_key, data_object_options={}
    ):
        self._get_data(directory)
        units = "dimensionless"
        data = None

        def _get_data_from_file(data_type, data_key):
            if data_type is None:
                if "value" in self.raw_data_file[data_key]:
                    data = self.raw_data_file[data_key]["value"]
                elif "values" in self.raw_data_file[data_key]:
                    data = self.raw_data_file[data_key]["values"]
                else:
                    data = self.raw_data_file[data_key]
                if "units" in self.raw_data_file[data_key]:
                    units = self.raw_data_file[data_key]["units"]
                else:
                    _logger.info(f"No units for {data_key}")
                    units = "dimensionless"
            else:
                if "value" in self.raw_data_file[data_type][data_key]:
                    data = self.raw_data_file[data_type][data_key]["value"]
                elif "values" in self.raw_data_file[data_type][data_key]:
                    data = self.raw_data_file[data_type][data_key]["values"]
                else:
                    data = self.raw_data_file[data_type][data_key]
                if "units" in self.raw_data_file[data_type][data_key]:
                    units = self.raw_data_file[data_type][data_key]["units"]
                else:
                    units = "dimensionless"

            return data, units

        if self.h5_mode:
            data, units = _get_data_from_file(data_type, data_key)
            data = data[()]
            if units != "dimensionless":
                units = units[()].decode()
        if self.json_mode:
            data, units = _get_data_from_file(data_type, data_key)
        if units == "None":
            units = "dimensionless"
        if isinstance(data, (np.ndarray, list)):
            if len(data) == 0:
                raise ValueError(
                    "No data found for directory {} data type {} data key {}".format(
                        directory, data_type, data_key
                    )
                )
            result = data
            idx, idx_str = self.get_key_indexes(data_key)
            try:
                data_object = PsData(
                    data_key,
                    data_type,
                    result,
                    units,
                    self.get_feasible_idxs(data=result),
                    custom_units=self.custom_units,
                    **data_object_options,
                )
                data_object.key_index = idx
                data_object.key_index_str = idx_str
                return data_object
            except RuntimeError as exc:
                _logger.warning(
                    "Could not create data for '{}' in directory '{}': {}".format(
                        data_key, directory, exc
                    )
                )
                return None
        _logger.warning(
            "Data for '{}' in directory '{}' is not an array (got {}); skipping.".format(
                data_key, directory, type(data).__name__
            )
        )
        return None

    def _get_nearest_key(self, directory, data_key, exact_key):
        t = time.time()

        def get_key(data_key, available_keys):
            if data_key in available_keys:
                _logger.debug(
                    "_get_nearest_key took (exact): {}".format(time.time() - t)
                )
                return [data_key]
            elif exact_key:
                return None
            near_keys = difflib.get_close_matches(
                data_key,
                available_keys,
                cutoff=self.search_cut_off,
                n=self.num_keys,
            )
            _logger.debug(
                "_get_nearest_key took (nearest): {}".format(time.time() - t),
            )
            if near_keys != []:
                return near_keys
            else:
                return None

        if self.sub_contents != []:
            for data_type in self.sub_contents:
                if data_type in self.file_index[directory]:
                    available_keys = self.file_index[directory][data_type]["data_keys"]
                    near_keys = get_key(data_key, available_keys)
                    if near_keys is not None:
                        break
        else:
            available_keys = self.file_index[directory]["data_keys"]
            near_keys = get_key(data_key, available_keys)
            data_type = None
        return near_keys, data_type

    def display_loaded_contents(self):
        _logger.info("---Displaying loaded data contents---")
        for d in self.file_index:
            _logger.info("Directory: {}".format(d))
        _logger.info("---Displaying available keys across all directories---")
        for key in self.unique_data_keys:
            _logger.info("Data key: {}".format(key))

    def _get_raw_data_contents(self, d):
        if self.h5_mode:
            if d == "":
                data_file = self.data_file
            else:
                data_file = self.data_file[d]
        elif self.json_mode:
            data_file = self.data_file
            if isinstance(self.raw_data_file, dict):
                for d in d.split("/"):
                    if d != "":
                        data_file = data_file[d]

        return data_file

    def get_dir_keys(self, main_key):
        self._get_data()
        return self.raw_data_file[main_key].keys()

    def get_raw_data(self):
        self._get_data()
        return np.array(self.raw_data_file[()])

    def get_feasible_idxs(self, data=None, val=None):
        """Return a boolean feasibility mask, or *None* if unavailable.

        Without *val*, the mask comes from the file's ``solve_successful``
        dataset in the current directory.  With *val* (and *data*), points
        whose value equals *val* are marked infeasible.
        """
        if val is None:
            if "solve_successful" in self.raw_data_file:
                return np.array(
                    self.raw_data_file["solve_successful"]["solve_successful"][()],
                    dtype=bool,
                )
            return None
        if data is None:
            raise ValueError("get_feasible_idxs requires data when val is given")
        return np.asarray(data) != val

    def _get_data(self, selected_directory=None, keys=None):
        self.cur_dir = None
        if selected_directory is not None:
            self.cur_dir = selected_directory
            self.raw_data_file = self._get_raw_data_contents(self.cur_dir)

    def get_key_indexes(self, key):
        skey = key.split("[")
        index_list = []
        if len(skey) > 1:
            for s in skey:

                if "]" in s:
                    index = s.split("]")[0]
                    index = index.split(",")
                    for idx in index:
                        try:
                            idx = float(idx)
                        except ValueError:
                            pass
                        index_list.append(idx)
            return index_list, ",".join(map(str, index_list))
        return None, None
