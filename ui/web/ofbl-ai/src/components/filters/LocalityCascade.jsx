import { useState, useEffect, forwardRef, useImperativeHandle } from 'react';
import { PlusIcon } from '@heroicons/react/20/solid';
import Select from '../common/Select';
import { getAccessibleBlocks, getAccessibleGPs, getAccessibleVillages } from '../../utils/localityUtils';

const LocalityCascade = forwardRef(function LocalityCascade({
  localityData,
  userRoles,
  onAdd,
  disabled = false,
}, ref) {
  const [selectedBlock, setSelectedBlock] = useState('');
  const [selectedGP, setSelectedGP] = useState('');
  const [selectedVillage, setSelectedVillage] = useState('');

  const [blockOptions, setBlockOptions] = useState([]);
  const [gpOptions, setGPOptions] = useState([]);
  const [villageOptions, setVillageOptions] = useState([]);

  // Expose methods to get and add pending selection programmatically
  useImperativeHandle(ref, () => ({
    getPendingSelection: () => {
      if (selectedBlock) {
        return {
          block: selectedBlock,
          gp: selectedGP || null,
          village: selectedVillage || null,
        };
      }
      return null;
    },
    addPendingSelection: () => {
      if (selectedBlock) {
        onAdd({
          block: selectedBlock,
          gp: selectedGP || null,
          village: selectedVillage || null,
        });
        // Reset selections
        setSelectedBlock('');
        setSelectedGP('');
        setSelectedVillage('');
        return true;
      }
      return false;
    },
    clearSelection: () => {
      setSelectedBlock('');
      setSelectedGP('');
      setSelectedVillage('');
    },
    hasPendingSelection: () => selectedBlock !== '',
  }));

  // Initialize block options
  useEffect(() => {
    if (localityData?.blocks && userRoles) {
      const accessibleBlocks = getAccessibleBlocks(localityData.blocks, userRoles);
      setBlockOptions([
        { value: '', label: 'Select Block...' },
        ...accessibleBlocks.map(b => ({ value: b.name, label: b.name })),
      ]);
    }
  }, [localityData, userRoles]);

  // Update GP options when block changes
  useEffect(() => {
    if (selectedBlock && localityData?.blocks) {
      const block = localityData.blocks.find(b => b.name === selectedBlock);
      if (block) {
        const accessibleGPs = getAccessibleGPs(block, userRoles);
        setGPOptions([
          { value: '', label: 'All GPs' },
          ...accessibleGPs.map(gp => ({ value: gp.name, label: gp.name })),
        ]);
      }
    } else {
      setGPOptions([]);
    }
    setSelectedGP('');
    setSelectedVillage('');
  }, [selectedBlock, localityData, userRoles]);

  // Update village options when GP changes
  useEffect(() => {
    if (selectedBlock && selectedGP && localityData?.blocks) {
      const block = localityData.blocks.find(b => b.name === selectedBlock);
      if (block) {
        const gp = block.GPs.find(g => g.name === selectedGP);
        if (gp) {
          const accessibleVillages = getAccessibleVillages(gp, selectedBlock, userRoles);
          setVillageOptions([
            { value: '', label: 'All Villages' },
            ...accessibleVillages.map(v => ({ value: v.name, label: v.name })),
          ]);
        }
      }
    } else {
      setVillageOptions([]);
    }
    setSelectedVillage('');
  }, [selectedBlock, selectedGP, localityData, userRoles]);

  const handleAdd = () => {
    if (selectedBlock) {
      onAdd({
        block: selectedBlock,
        gp: selectedGP || null,
        village: selectedVillage || null,
      });
      // Reset selections
      setSelectedBlock('');
      setSelectedGP('');
      setSelectedVillage('');
    }
  };

  const canAdd = selectedBlock !== '';

  return (
    <div className="flex flex-wrap items-end gap-3">
      <Select
        label="Block"
        value={selectedBlock}
        onChange={setSelectedBlock}
        options={blockOptions}
        placeholder="Select Block..."
        disabled={disabled}
        className="w-full sm:w-48"
      />
      <Select
        label="Gram Panchayat"
        value={selectedGP}
        onChange={setSelectedGP}
        options={gpOptions}
        placeholder="All GPs"
        disabled={disabled || !selectedBlock}
        className="w-full sm:w-48"
      />
      <Select
        label="Village"
        value={selectedVillage}
        onChange={setSelectedVillage}
        options={villageOptions}
        placeholder="All Villages"
        disabled={disabled || !selectedGP}
        className="w-full sm:w-48"
      />
      <button
        type="button"
        onClick={handleAdd}
        disabled={disabled || !canAdd}
        className="btn-secondary flex items-center"
      >
        <PlusIcon className="h-4 w-4 mr-1" />
        Add
      </button>
    </div>
  );
});

export default LocalityCascade;
